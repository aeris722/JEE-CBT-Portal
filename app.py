import base64
import hashlib
import json
import os
import re
import secrets
import sqlite3
import tempfile
import time
from io import BytesIO
from pathlib import Path
from urllib.parse import urlencode

import requests
from cryptography.fernet import Fernet, InvalidToken
from flask import Flask, abort, g, jsonify, request, send_file, session
from PIL import Image, ImageOps
from werkzeug.exceptions import HTTPException
from werkzeug.security import check_password_hash, generate_password_hash

import coaching
from engine import SUBJECTS, choose, plan, profile, review_queue, summarize, valid

ROOT = Path(__file__).resolve().parent
DATA = Path(os.environ.get("LAKSHYA_DATA_DIR", ROOT / ".private"))
DATA.mkdir(parents=True, exist_ok=True, mode=0o700)
os.umask(0o077)


def read(name):
    return json.loads((DATA / (name + ".json")).read_text())


def opaque():
    return secrets.token_urlsafe(32)


def now():
    return int(time.time())


def save_secret(path, value):
    with path.open("x") as f:
        f.write(value)


def public_origin():
    path = DATA / "public-origin"
    configured = os.environ.get("LAKSHYA_ORIGIN") or os.environ.get(
        "RENDER_EXTERNAL_URL"
    )
    if not configured and not path.exists():
        return None
    address = (configured or path.read_text()).strip().removesuffix("/")
    if not re.fullmatch(r"https://[a-zA-Z0-9.-]+(?::[0-9]{1,5})?", address):
        raise ValueError("Expected a single HTTPS origin in .private/public-origin")
    return address


if not (DATA / "secret").exists():
    save_secret(DATA / "secret", opaque())
if not (DATA / "gemini.fernet").exists():
    save_secret(DATA / "gemini.fernet", Fernet.generate_key().decode())
KEYSTORE = Fernet((DATA / "gemini.fernet").read_bytes())
app = Flask(__name__)
app.config.update(
    SECRET_KEY=(DATA / "secret").read_text(),
    PUBLIC_ORIGIN=public_origin(),
    MAX_CONTENT_LENGTH=2_000_000,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_NAME="orbit_gate",
)
app.config["SESSION_COOKIE_SECURE"] = bool(app.config["PUBLIC_ORIGIN"])
PAPERS = read("papers")
INDEX = {p["id"]: p for p in PAPERS}
BANK = {q["id"]: q for p in PAPERS for q in p["items"]}
SUPA = os.getenv("SUPABASE_URL", "").rstrip("/")
PUB = os.getenv("SUPABASE_PUBLISHABLE_KEY", "")
SSO = bool(PUB and re.fullmatch(r"https://[a-z0-9-]+\.supabase\.co", SUPA))
DB = DATA / "orbit.sqlite"


def db():
    if "con" not in g:
        g.con = sqlite3.connect(DB, timeout=10)
        g.con.row_factory = sqlite3.Row
    return g.con


@app.teardown_appcontext
def close(_):
    if "con" in g:
        g.con.close()


def init():
    with sqlite3.connect(DB) as c:
        c.executescript("""
        PRAGMA journal_mode=WAL;
        CREATE TABLE IF NOT EXISTS users(email TEXT PRIMARY KEY, password TEXT, owner INT NOT NULL DEFAULT 0);
        CREATE UNIQUE INDEX IF NOT EXISTS owner ON users(owner) WHERE owner=1;
        CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY,email TEXT,expires INTEGER);
        CREATE TABLE IF NOT EXISTS attempts(id TEXT PRIMARY KEY,email TEXT,data TEXT);
        CREATE INDEX IF NOT EXISTS account ON attempts(email);
        CREATE TABLE IF NOT EXISTS prefs(email TEXT PRIMARY KEY,data TEXT);
        CREATE TABLE IF NOT EXISTS gemini_keys(email TEXT PRIMARY KEY REFERENCES users(email), encrypted BLOB NOT NULL);
        CREATE TABLE IF NOT EXISTS learner_reports(
            email TEXT PRIMARY KEY REFERENCES users(email),
            results TEXT NOT NULL, pdf BLOB NOT NULL
        );
        CREATE TABLE IF NOT EXISTS failures(ip TEXT,at INTEGER);
        CREATE TABLE IF NOT EXISTS invitations(email TEXT PRIMARY KEY, digest TEXT NOT NULL, expires INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS suspended(email TEXT PRIMARY KEY);
        CREATE TABLE IF NOT EXISTS drafts(id TEXT PRIMARY KEY,email TEXT,expires INTEGER,data TEXT);
        """)


init()


def provision(email, owner=False):
    email = email.strip().lower()
    if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email):
        raise ValueError("Expected an email.")
    password = opaque()
    with sqlite3.connect(DB) as c:
        c.execute(
            "INSERT INTO users VALUES(?,?,?)",
            (email, generate_password_hash(password), int(owner)),
        )
        # A private offline login for invited users, separate from OAuth.
        save_secret(
            DATA
            / (
                "owner-access.txt"
                if owner
                else hashlib.sha256(email.encode()).hexdigest()[:12] + ".txt"
            ),
            password + "\n",
        )


def token_hash():
    return hashlib.sha256(request.cookies.get("orbit", "").encode()).hexdigest()


def authenticate(email):
    token = opaque()
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        if c.execute("SELECT 1 FROM suspended WHERE email=?", (email,)).fetchone():
            abort(403, "This account is paused. Contact the person who invited you.")
        if "auth_attempt" in g:
            c.execute("DELETE FROM failures WHERE rowid=?", (g.auth_attempt,))
        c.execute(
            "DELETE FROM sessions WHERE token=? OR expires<?", (token_hash(), now())
        )
        c.execute(
            "INSERT INTO sessions VALUES(?,?,?)",
            (hashlib.sha256(token.encode()).hexdigest(), email, now() + 30 * 86400),
        )
    r = jsonify(ok=True)
    r.set_cookie(
        "orbit",
        token,
        httponly=True,
        samesite="Lax",
        secure=secure(),
        max_age=30 * 86400,
    )
    return r


def secure():
    return (
        bool(app.config["PUBLIC_ORIGIN"])
        or request.is_secure
        or request.headers.get("Origin") == "https://" + request.host
        or request.headers.get("X-Forwarded-Proto", "").split(",")[0] == "https"
    )


def origin():
    # A TLS-terminating proxy can replace Host with the backend address.
    # Pin the browser-facing origin independently of forwarded host headers.
    if app.config["PUBLIC_ORIGIN"]:
        return app.config["PUBLIC_ORIGIN"]
    return ("https" if secure() else "http") + "://" + request.host


@app.before_request
def guard():
    if request.method == "POST":
        if request.headers.get("Sec-Fetch-Site") == "cross-site":
            abort(403, "Open Lakshya directly in a new tab before trying again.")
        if not request.is_json or request.headers.get("X-Orbit") != "1":
            abort(
                403,
                "Lakshya could not verify the request. Refresh the page and try again.",
            )
        if "Origin" in request.headers and request.headers["Origin"] != origin():
            abort(
                403,
                "This page address does not match Lakshya’s private link. Reopen the private link.",
            )
        if not isinstance(request.json, dict):
            abort(400)
    if request.path.startswith("/api/") and request.endpoint not in (
        "login",
        "register",
        "config",
        "google",
        "exchange",
    ):
        row = (
            db()
            .execute(
                "SELECT users.email,owner FROM users JOIN sessions USING(email) WHERE token=? AND expires>? AND users.email NOT IN (SELECT email FROM suspended)",
                (token_hash(), now()),
            )
            .fetchone()
        )
        if not row:
            abort(401)
        g.email = row["email"]
        g.owner = bool(row["owner"])


@app.after_request
def harden(res):
    res.headers.update(
        {
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
            "Referrer-Policy": "no-referrer",
            "X-Frame-Options": "DENY",
            "Content-Security-Policy": "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; frame-ancestors 'none'; base-uri 'none'; object-src 'none'; form-action 'self'",
        }
    )
    return res


@app.errorhandler(HTTPException)
def error(e):
    return jsonify(error=e.description), e.code


@app.errorhandler(ValueError)
def invalid(e):
    return jsonify(error=str(e)[:200]), 400


@app.errorhandler(KeyError)
@app.errorhandler(TypeError)
def bad(_):
    return jsonify(error="Invalid request"), 400


@app.get("/")
def index():
    return send_file(ROOT / "index.html")


@app.get("/healthz")
def health():
    db().execute("SELECT 1 FROM users LIMIT 1").fetchone()
    return {"ready": True}


@app.get("/exam-logo/<name>")
def exam_logo(name):
    if name not in ("nta", "iitd"):
        abort(404)
    path = DATA / "logos" / (name + ".png")
    if not path.exists():
        path = ROOT / "static" / (name + ".png")
    return send_file(path if path.exists() else ROOT / "static" / "logo.svg")


@app.get("/api/config")
def config():
    return {"google": SSO}


def throttle_auth():
    ip = request.remote_addr
    with db() as c:
        c.execute("DELETE FROM failures WHERE at<?", (now() - 300,))
        if (
            c.execute("SELECT count(*) FROM failures WHERE ip=?", (ip,)).fetchone()[0]
            >= 15
        ):
            abort(429)
        # The public reverse proxy can give many learners the same remote
        # address. Count outstanding and failed checks, not successful logins.
        g.auth_attempt = c.execute(
            "INSERT INTO failures VALUES(?,?)", (ip, now())
        ).lastrowid


@app.post("/api/invite")
def invite():
    if not g.owner:
        abort(403)
    address = required_text("email").lower()
    if (
        not re.fullmatch(r"[a-z0-9][a-z0-9.]{4,28}[a-z0-9]@gmail\.com", address)
        or ".." in address
    ):
        abort(400, "Enter a Gmail address.")
    token = secrets.token_urlsafe(18)
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        if c.execute("SELECT 1 FROM users WHERE email=?", (address,)).fetchone():
            abort(409, "This account already exists.")
        c.execute("DELETE FROM invitations WHERE expires <= ?", (now(),))
        c.execute(
            "INSERT OR REPLACE INTO invitations VALUES(?,?,?)",
            (address, hashlib.sha256(token.encode()).hexdigest(), now() + 86400),
        )
    return {"invite": token, "members": members()}


def required_text(field):
    value = request.json.get(field)
    if not isinstance(value, str) or not value.strip() or len(value) > 512:
        abort(400, "Check the information you entered.")
    return value.strip()


def members():
    if not g.owner:
        abort(403)
    return [
        dict(row)
        for row in db().execute(
            """
        SELECT email, 'Invited' AS status, expires FROM invitations WHERE expires > ?
        UNION ALL
        SELECT u.email, CASE WHEN s.email IS NULL THEN 'Active' ELSE 'Paused' END, NULL
        FROM users AS u LEFT JOIN suspended AS s ON u.email=s.email
        WHERE u.owner=0
        ORDER BY email
    """,
            (now(),),
        )
    ]


@app.post("/api/access")
def access():
    if not g.owner:
        abort(403)
    address = required_text("email").lower()
    operation = request.json["operation"]
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        if operation == "cancel":
            if not c.execute(
                "DELETE FROM invitations WHERE email=?", (address,)
            ).rowcount:
                abort(409, "The invitation is no longer pending. Refresh Settings.")
        elif operation in ("pause", "resume"):
            if not c.execute(
                "SELECT 1 FROM users WHERE email=? AND owner=0", (address,)
            ).fetchone():
                abort(404)
            if operation == "pause":
                c.execute("INSERT OR IGNORE INTO suspended VALUES(?)", (address,))
                c.execute("DELETE FROM sessions WHERE email=?", (address,))
            else:
                c.execute("DELETE FROM suspended WHERE email=?", (address,))
        else:
            abort(400)
    return {"members": members()}


@app.post("/api/register")
def register():
    throttle_auth()
    email = required_text("email").lower()
    secret = required_text("password")
    if not 12 <= len(secret) <= 128 or email == secret.lower():
        abort(400, "Choose a unique access code of 12 to 128 characters.")
    invitation = required_text("invite")
    if secret == invitation:
        abort(400, "Choose a personal access code different from the invitation.")
    digest = hashlib.sha256(invitation.encode()).hexdigest()
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        used = c.execute(
            "DELETE FROM invitations WHERE email=? AND digest=? AND expires>?",
            (email, digest, now()),
        )
        if (
            not used.rowcount
            or c.execute("SELECT 1 FROM users WHERE email=?", (email,)).fetchone()
        ):
            abort(
                403,
                "Check the Gmail address and one-time invite. Existing accounts should sign in.",
            )
        c.execute(
            "INSERT INTO users VALUES(?,?,0)", (email, generate_password_hash(secret))
        )
    return authenticate(email)


@app.post("/api/login")
def login():
    throttle_auth()
    email = required_text("email").lower()
    row = db().execute("SELECT password FROM users WHERE email=?", (email,)).fetchone()
    pw = request.json["password"]
    if (
        not isinstance(pw, str)
        or len(pw) > 250
        or not row
        or not check_password_hash(row[0], pw.strip())
    ):
        abort(401, "Check your invited email and private access code.")
    return authenticate(email)


@app.post("/api/google")
def google():
    if not SSO:
        abort(503, "Google sign-in requires Supabase configuration.")
    verifier = opaque()
    session["pkce"] = verifier
    challenge = (
        base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest())
        .decode()
        .rstrip("=")
    )
    return {
        "url": SUPA
        + "/auth/v1/authorize?"
        + urlencode(
            {
                "provider": "google",
                "redirect_to": origin() + "/",
                "code_challenge": challenge,
                "code_challenge_method": "s256",
            }
        )
    }


@app.post("/api/exchange")
def exchange():
    verifier = session.pop("pkce", None)
    if not SSO or not verifier:
        abort(403)
    try:
        r = requests.post(
            SUPA + "/auth/v1/token?grant_type=pkce",
            headers={"apikey": PUB},
            json={"auth_code": request.json["code"], "code_verifier": verifier},
            timeout=15,
        )
        if not r.ok:
            abort(403, "Google authorization expired.")
        u = r.json()["user"]
        email = u["email"].lower()
        if (
            not u.get("email_confirmed_at")
            or u["app_metadata"].get("provider") != "google"
            or not any(
                i["provider"] == "google"
                and i["identity_data"].get("email_verified") is True
                and i["identity_data"].get("email", "").lower() == email
                for i in u["identities"]
            )
        ):
            abort(403)
        account = (
            db().execute("SELECT owner FROM users WHERE email=?", (email,)).fetchone()
        )
        if not account:
            abort(403, "This account has no invitation.")
        if account["owner"]:
            abort(403, "Sign in with your private owner code.")
        return authenticate(email)
    except requests.RequestException:
        abort(503, "Supabase is unavailable.")


@app.post("/api/logout")
def logout():
    with db() as c:
        c.execute("DELETE FROM sessions WHERE token=?", (token_hash(),))
    session.clear()
    r = jsonify(ok=True)
    r.delete_cookie("orbit")
    return r


@app.post("/api/clear-practice")
def clear_practice():
    # Reauthenticate the signed-in account and reject stale reset requests.
    if not g.owner or required_text("email").lower() != g.email:
        abort(403)
    throttle_auth()
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        row = c.execute(
            "SELECT password FROM users WHERE email=?", (g.email,)
        ).fetchone()
        if not row or not check_password_hash(row[0], required_text("password")):
            abort(403)
        c.execute("DELETE FROM failures WHERE rowid=?", (g.auth_attempt,))
        attempts_to_clear = c.execute(
            "SELECT id,data FROM attempts WHERE email=?", (g.email,)
        ).fetchall()
        if sorted(r["id"] for r in attempts_to_clear) != request.json.get("attemptIds"):
            abort(409, "Your attempts have changed. Refresh and check them again.")
        if any(not json.loads(r["data"]).get("finish") for r in attempts_to_clear):
            abort(409, "Finish your current test before clearing practice.")
        c.execute("DELETE FROM attempts WHERE email=?", (g.email,))
    return {"removed": len(attempts_to_clear)}


def prefs():
    row = db().execute("SELECT data FROM prefs WHERE email=?", (g.email,)).fetchone()
    return json.loads(row[0]) if row else {"status": {}, "saved": [], "notes": {}}


def avatar(value):
    if not value:
        return ""
    if (
        not isinstance(value, str)
        or len(value) > 150000
        or not value.startswith("data:image/jpeg;base64,")
    ):
        abort(400, "Select a smaller image.")
    try:
        raw = base64.b64decode(value.split(",", 1)[1], validate=True)
        with Image.open(BytesIO(raw), formats=("JPEG",)) as image:
            if max(image.size) > 512:
                abort(400, "Image too large.")
            output = BytesIO()
            ImageOps.fit(image.convert("RGB"), (192, 192)).save(
                output, format="JPEG", quality=88
            )
            return (
                "data:image/jpeg;base64," + base64.b64encode(output.getvalue()).decode()
            )
    except (OSError, ValueError, Image.DecompressionBombError):
        abort(400, "Choose a valid profile picture.")


@app.post("/api/preferences")
def preferences():
    body = request.json
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        p = prefs()
        id = body["id"]
        if id == "account":
            name = body["name"]
            if not isinstance(name, str) or len(name) > 55:
                abort(400, "Use a shorter name.")
            p["name"] = name.strip()
            if "picture" in body:
                p["picture"] = avatar(body["picture"])
        elif id in INDEX and "ranks" in body:
            ranks = body["ranks"]
            if not history():
                abort(403)
            if (
                not isinstance(ranks, list)
                or len(ranks) != 4
                or any(
                    n is not None and (type(n) is not int or not 1 <= n <= 10000000)
                    for n in ranks
                )
            ):
                abort(400, "Enter positive whole ranks or leave the fields empty.")
            if id not in history():
                abort(400, "This workspace has no imported results for this paper.")
            if history()[id]["rank"] and ranks[0] is not None:
                abort(400, "A published rank is already available.")
            p.setdefault("ranks", {})[id] = ranks
        elif id in INDEX and body.get("status") in ["To do", "In progress", "Done"]:
            p["status"][id] = body["status"]
        elif id in BANK and "saved" in body:
            saved = set(p["saved"])
            (saved.add if body["saved"] else saved.discard)(id)
            p["saved"] = list(saved)
        elif id in BANK and isinstance(body.get("note"), str):
            p["notes"][id] = body["note"][:1500]
        else:
            abort(400)
        c.execute("INSERT OR REPLACE INTO prefs VALUES(?,?)", (g.email, json.dumps(p)))
    return p


def validate_results(results):
    if (
        not isinstance(results, dict)
        or not results
        or not results.keys() <= INDEX.keys()
    ):
        abort(400, "Check the paper IDs in the report.")
    fields = {"score", "maximum", "subjects", "rank", "air", "percentile", "kind"}
    for pid, row in results.items():
        if not isinstance(row, dict) or row.keys() != fields:
            abort(400)
        paper = INDEX[pid]
        marks = row["subjects"]
        maximum = paper["maximum"]
        if (
            type(row["maximum"]) is not int
            or row["maximum"] != maximum
            or row["kind"] != paper["name"].split()[0]
            or not isinstance(marks, list)
            or len(marks) != 3
            or any(type(v) is not int or abs(v) * 3 > maximum for v in marks)
            or type(row["score"]) is not int
            or sum(marks) != row["score"]
            or type(row["percentile"]) not in (float, int)
            or not 0 <= row["percentile"] <= 100
            or any(
                v is not None and (type(v) is not int or not 1 <= v <= 10_000_000)
                for v in (row["rank"], row["air"])
            )
        ):
            abort(400, "Check the marks and ranks against the paper.")


def fill_owner_ranks(results):
    """Accept late ranks only when all previously published fields agree."""
    validate_results(results)
    current = read("history")
    updated = 0
    for pid, row in results.items():
        if pid not in current:
            abort(409, "No original score for this paper.")
        original = current[pid]
        changed = {k for k in row if original[k] != row[k]}
        if not changed <= {"rank", "air"} or any(
            original[k] is not None for k in changed
        ):
            abort(409, "The new report conflicts with a published result.")
        if changed:
            current[pid] = row
            updated += 1
    if updated:
        with tempfile.TemporaryDirectory(dir=DATA) as folder:
            new = Path(folder) / "history.json"
            new.write_text(json.dumps(current))
            new.replace(DATA / "history.json")
    return updated


@app.post("/api/owner-ranks")
def owner_ranks():
    if not g.owner or required_text("email").lower() != g.email:
        abort(403)
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        return {"updated": fill_owner_ranks(request.json["history"])}


@app.post("/api/learner-report")
def add_learner_report():
    if not g.owner:
        abort(403)
    email = required_text("email").lower()
    results = request.json["history"]
    validate_results(results)
    pdf = base64.b64decode(request.json["pdf"], validate=True)
    if not pdf.startswith(b"%PDF-") or not pdf.rstrip().endswith(b"%%EOF"):
        abort(400, "Expected a PDF report.")
    encoded = json.dumps(results, sort_keys=True, separators=(",", ":"))
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        if not c.execute(
            "SELECT 1 FROM users WHERE email=? AND owner=0", (email,)
        ).fetchone():
            abort(404)
        c.execute(
            "INSERT INTO learner_reports(email,results,pdf) VALUES(?,?,?) ON CONFLICT(email) DO NOTHING",
            (email, encoded, pdf),
        )
        saved = c.execute(
            "SELECT results,pdf FROM learner_reports WHERE email=?", (email,)
        ).fetchone()
        if saved["results"] != encoded or saved["pdf"] != pdf:
            abort(409, "This account already has a different report.")
    return {
        "email": email,
        "papers": len(results),
        "sha256": hashlib.sha256(saved["pdf"]).hexdigest(),
    }


@app.get("/api/my-report.pdf")
def my_report():
    row = (
        db()
        .execute("SELECT pdf FROM learner_reports WHERE email=?", (g.email,))
        .fetchone()
    )
    if row is None:
        abort(404)
    return send_file(
        BytesIO(row["pdf"]),
        mimetype="application/pdf",
        download_name="Performance-report.pdf",
        as_attachment=True,
    )


def history():
    if "results" not in g:
        if g.owner:
            g.results = read("history")
        else:
            row = (
                db()
                .execute(
                    "SELECT results FROM learner_reports WHERE email=?", (g.email,)
                )
                .fetchone()
            )
            g.results = json.loads(row["results"]) if row else {}
    return g.results


def put(a):
    db().execute(
        "UPDATE attempts SET data=? WHERE id=? AND email=?",
        (json.dumps(a), a["id"], g.email),
    )


def get(id):
    row = (
        db()
        .execute("SELECT data FROM attempts WHERE id=? AND email=?", (id, g.email))
        .fetchone()
    )
    if not row:
        abort(404)
    return json.loads(row[0])


def finish(a):
    a["finish"] = min(now(), a["deadline"])
    a["report"] = summarize(a, BANK)
    put(a)


def attempts():
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        aa = [
            json.loads(r[0])
            for r in c.execute(
                "SELECT data FROM attempts WHERE email=? ORDER BY rowid DESC",
                (g.email,),
            )
        ]
        for a in aa:
            if not a.get("finish") and now() >= a["deadline"]:
                finish(a)
        return aa


def short(a):
    d = {k: v for k, v in a.items() if k not in ("state", "report", "ids", "coach")}
    d["count"] = len(a["ids"])
    if a.get("report"):
        d.update({k: a["report"][k] for k in ["score", "maximum", "active", "elapsed"]})
        d["subjects"] = [
            sum(
                r["marks"] for r in a["report"]["rows"] if BANK[r["id"]]["subject"] == s
            )
            for s in SUBJECTS
        ]
        d["negatives"] = -sum(min(0, r["marks"]) for r in a["report"]["rows"])
        d["changes"] = sum(r["delta"] for r in a["report"]["rows"])
    return d


@app.get("/api/home")
def home():
    aa = attempts()
    h = history()
    pref = prefs()
    recent = {}
    for a in sorted(aa, key=lambda a: a.get("finish", 0)):
        for idx, row in enumerate(a.get("report", {}).get("rows", [])):
            q = BANK[row["id"]]
            recent[q["id"]] = {
                "id": q["id"],
                "paper": q["paper"],
                "subject": q["subject"],
                "n": q["n"],
                "exam": a["exam"],
                "status": row["status"],
                "attempt": a["id"],
                "idx": idx,
            }
    queue = review_queue(aa, now())
    return {
        "email": g.email,
        "owner": g.owner,
        **({"members": members()} if g.owner else {}),
        "prefs": pref,
        "history": h,
        "hasReport": not g.owner and bool(h),
        "hasGeminiKey": db()
        .execute("SELECT 1 FROM gemini_keys WHERE email=?", (g.email,))
        .fetchone()
        is not None,
        "attempts": list(map(short, aa)),
        "mistakes": [
            dict(r, **queue.get(r["id"], {}))
            for r in recent.values()
            if r["id"] in queue or r["id"] in pref["saved"]
        ],
        "papers": [
            {
                k: v
                for k, v in p.items()
                if k not in ["items", "file", "keyPages", "missing", "flags"]
            }
            for p in PAPERS
        ],
        "profile": profile(PAPERS, h, aa, BANK),
    }


GEMINI_MODEL = "gemini-3.1-flash-lite"
GEMINI_URL = f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent"


def validate_gemini_key(raw):
    key = raw.strip() if isinstance(raw, str) else ""
    if not re.fullmatch(r"(?:AIza[A-Za-z0-9_-]{35}|AQ[A-Za-z0-9._-]{30,510})", key):
        abort(
            400, "Enter a valid Gemini API key from Google AI Studio or use local mode."
        )
    return key


@app.post("/api/gemini-key")
def gemini_key():
    # Do not save a key to the wrong account after a login change in another tab.
    if request.json.get("account") != g.email:
        abort(409, "Account changed. Refresh before editing the key.")
    if request.json.get("remove") is True:
        with db() as c:
            c.execute("DELETE FROM gemini_keys WHERE email=?", (g.email,))
        return {"hasGeminiKey": False}
    key = validate_gemini_key(request.json.get("apiKey"))
    encrypted = KEYSTORE.encrypt(json.dumps([g.email, key]).encode())
    with db() as c:
        c.execute(
            "INSERT OR REPLACE INTO gemini_keys VALUES(?,?)", (g.email, encrypted)
        )
    return {"hasGeminiKey": True}


def request_key():
    if "apiKey" in request.json:
        return validate_gemini_key(request.json["apiKey"])
    row = (
        db()
        .execute("SELECT encrypted FROM gemini_keys WHERE email=?", (g.email,))
        .fetchone()
    )
    if not row:
        abort(400, "Add your Gemini key in Settings or enter it for this request.")
    try:
        email, key = json.loads(KEYSTORE.decrypt(row["encrypted"]))
    except (InvalidToken, ValueError, TypeError):
        abort(400, "Re-save your Gemini key in Settings.")
    if email != g.email:
        abort(400, "Re-save your Gemini key in Settings.")
    return validate_gemini_key(key)


def ask(prompt, payload):
    key = request_key()
    generation = {"maxOutputTokens": 4096}
    if "groups" in payload:
        generation.update(
            responseMimeType="application/json",
            responseSchema={"type": "ARRAY", "items": {"type": "INTEGER"}},
        )
    else:
        if not payload.get("evidence"):
            abort(400, "Complete a graded practice set before asking for analysis.")
        generation.update(
            responseMimeType="application/json",
            responseSchema=coaching.schema(payload["evidence"]),
        )
    try:
        resp = requests.post(
            GEMINI_URL,
            headers={"x-goog-api-key": key},
            json={
                "systemInstruction": {"parts": [{"text": prompt}]},
                "contents": [
                    {"role": "user", "parts": [{"text": json.dumps(payload)}]}
                ],
                "generationConfig": generation,
            },
            timeout=(5, 45),
            allow_redirects=False,
        )
        if resp.status_code in [400, 401, 403]:
            abort(
                400,
                "Gemini rejected this request. Check the API key and its model access in Google AI Studio.",
            )
        if resp.status_code == 429:
            abort(429, "Gemini quota reached. Retry later or use local practice.")
        if resp.status_code != 200:
            abort(502, "Gemini is unavailable. Retry later or use local mode.")
        candidate = resp.json()["candidates"][0]
        if candidate.get("finishReason") != "STOP":
            abort(
                502,
                "Gemini did not return a complete response. Try again or use local mode.",
            )
        answer = "".join(
            part["text"]
            for part in candidate["content"]["parts"]
            if not part.get("thought") and isinstance(part.get("text"), str)
        ).strip()
        if not answer or key in answer:
            abort(502, "Gemini did not return a usable response.")
        if "groups" in payload:
            return answer[:12000]
        try:
            return coaching.parse(answer, payload["evidence"])
        except (ValueError, KeyError, TypeError, IndexError):
            abort(502, "Gemini returned an incomplete analysis. Please try again.")
    except (
        requests.RequestException,
        KeyError,
        ValueError,
        IndexError,
        TypeError,
        AttributeError,
    ):
        abort(
            502,
            "Gemini is unavailable. Local practice and reports are available.",
        )


def make_draft(data):
    id = opaque()
    with db() as c:
        c.execute("DELETE FROM drafts WHERE expires<?", (now(),))
        c.execute(
            "INSERT INTO drafts VALUES(?,?,?,?)",
            (id, g.email, now() + 3600, json.dumps(data)),
        )
    return id


def draft(id):
    row = (
        db()
        .execute(
            "SELECT data FROM drafts WHERE id=? AND email=? AND expires>?",
            (id, g.email, now()),
        )
        .fetchone()
    )
    if not row:
        abort(404, "Practice selection expired. Choose your test again.")
    return json.loads(row[0])


@app.post("/api/prepare")
def prepare():
    cfg = request.json
    if cfg.get("paper"):
        p = INDEX[cfg["paper"]]
        subject = cfg.get("subject", "All")
        if subject not in SUBJECTS + ["All"]:
            abort(400)
        ids = [q["id"] for q in p["items"] if subject in ("All", q["subject"])]
        if any(BANK[id]["issues"] for id in ids):
            abort(409, "This paper needs review before use.")
        data = {
            "paper": p["id"],
            "name": p["name"],
            "exam": p["exam"],
            "mode": "Full" if subject == "All" else "Subject",
            "subject": subject,
            "minutes": 180 if subject == "All" else 60,
            "ids": ids,
        }
    else:
        aa = attempts()
        due = {id for id, v in review_queue(aa, now()).items() if v["ready"]}
        groups = plan(cfg, PAPERS, BANK, aa, prefs()["saved"], due)
        minutes = cfg["minutes"]
        if type(minutes) != int or not 1 <= minutes <= 540:
            abort(400, "Choose 1–540 minutes.")
        data = {
            "paper": None,
            "name": "Custom practice",
            "exam": cfg["exam"],
            "mode": "Custom",
            "subject": cfg["subject"],
            "minutes": minutes,
            "groups": groups,
        }
        if cfg.get("ai"):
            payload = {
                "learner": profile(PAPERS, history(), aa, BANK)[cfg["exam"]],
                "groups": [],
            }
            i = 0
            for group in groups:
                payload["groups"].append(
                    {
                        "subject": group["subject"],
                        "kind": group["kind"],
                        "take": group["take"],
                        "candidates": [
                            [i + j, BANK[id]["challenge"]]
                            for j, id in enumerate(group["options"])
                        ],
                    }
                )
                i += len(group["options"])
            data["payload"] = payload
            return {"draft": make_draft(data), "payload": payload}
        data["ids"] = choose(
            groups,
            BANK,
            learner=profile(PAPERS, history(), aa, BANK)[cfg["exam"]]["subjects"],
        )
    return prepared(data)


@app.post("/api/balance")
def balance():
    data = draft(request.json["draft"])
    raw = ask(
        "Select exactly take different candidate indexes per group. [index,estimated difficulty 0..1]. Balance easy, medium, stretch. Tilt toward mastery for weaker subjects. Return only a JSON array of integer indexes.",
        data["payload"],
    )
    try:
        picks = json.loads(raw)
        if (
            not isinstance(picks, list)
            or any(type(i) is not int for i in picks)
            or len(picks) != len(set(picks))
        ):
            abort(502, "Invalid selection from provider. Retry or use local balancing.")
    except ValueError:
        abort(502, "Invalid choice from provider. Retry or use local balancing.")
    data["ids"] = choose(data["groups"], BANK, picks)
    if len(data["ids"]) != len(picks):
        abort(502, "Unexpected Gemini selection. Retry or use local balancing.")
    data["name"] = "Gemini practice"
    return prepared(data)


def prepared(data):
    for k in ("groups", "payload"):
        data.pop(k, None)
    counts = {}
    for id in data["ids"]:
        q = BANK[id]
        group = (q["subject"], q["section"], q["kind"], q["points"], q["penalty"])
        counts[group] = counts.get(group, 0) + 1
    return {
        "draft": make_draft(data),
        "details": {k: v for k, v in data.items() if k != "ids"},
        "rules": [[*key, n] for key, n in counts.items()],
    }


@app.post("/api/repeat/<id>")
def repeat(id):
    original = get(id)
    if not original.get("finish"):
        abort(400)
    return prepared(
        {
            k: original[k]
            for k in ["paper", "name", "mode", "exam", "subject", "minutes", "ids"]
        }
    )


@app.post("/api/start")
def start():
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        a = draft(request.json["draft"])
        if not a.get("ids") or request.json.get("ack") is not True:
            abort(400)
        t = now()
        a.update(
            id=opaque(), start=t, deadline=t + a["minutes"] * 60, state={}, revision=0
        )
        c.execute(
            "INSERT INTO attempts VALUES(?,?,?)", (a["id"], g.email, json.dumps(a))
        )
        c.execute("DELETE FROM drafts WHERE id=?", (request.json["draft"],))
    return {"id": a["id"]}


def validate(state, a):
    ids = set(a["ids"])
    if not isinstance(state, dict) or state.get("current") not in ids:
        abort(400)
    for name in ("answers", "pending"):
        if not isinstance(state.get(name), dict):
            abort(400)
        for id, val in state[name].items():
            if id not in ids or not valid(BANK[id], val):
                abort(400, "Invalid response format.")
    if any(id not in ids for id in state["review"]):
        abort(400)
    if not isinstance(state["visits"], list) or len(state["visits"]) > 12000:
        abort(400)
    total = 0
    for v in state["visits"]:
        if v["id"] not in ids or not valid(BANK[v["id"]], v.get("answer", "")):
            abort(400)
        for k in ("at", "time", "changes"):
            if type(v[k]) not in (float, int) or not 0 <= v[k] <= 50000:
                abort(400)
        total += v["time"]
    if total > now() - a["start"] + 10:
        abort(400, "Check the clock and reload.")
    return state


@app.route("/api/attempt/<id>", methods=["GET", "POST"])
def attempt(id):
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        a = get(id)
        if not a.get("finish"):
            if now() >= a["deadline"]:
                finish(a)
            elif request.method == "POST":
                if request.json["revision"] != a["revision"]:
                    abort(409, "Another tab saved this test. Reload to continue.")
                a["state"] = validate(request.json["state"], a)
                a["revision"] += 1
                if request.json.get("submit"):
                    finish(a)
                else:
                    put(a)
                    return {"revision": a["revision"], "now": now()}
    fields = (
        "id",
        "paper",
        "n",
        "local",
        "section",
        "subject",
        "kind",
        "points",
        "penalty",
        "pages",
        "shared",
    )
    return dict(
        **a, now=now(), questions=[{k: BANK[id][k] for k in fields} for id in a["ids"]]
    )


@app.get("/api/media/<id>/<qid>/<kind>")
def media(id, qid, kind):
    a = get(id)
    if qid not in a["ids"] or kind not in ("q", "s", "views"):
        abort(404)
    if kind == "views":
        path = DATA / "views" / (qid + ".json")
        if not path.exists():
            abort(404)
        return send_file(
            path, mimetype="application/json", conditional=False, etag=False
        )
    if kind == "s" and (not a.get("finish") or not BANK[qid]["solution"]):
        abort(403)
    return send_file(
        DATA / "bank" / (qid + ("-s" if kind == "s" else "") + ".png"),
        conditional=False,
        etag=False,
    )


@app.post("/api/analysis/<exam>")
def analysis(exam):
    if exam not in ["Main", "Advanced"]:
        abort(400)
    aa = attempts()
    learner = profile(PAPERS, history(), aa, BANK)[exam]
    payload = {
        "exam": exam,
        "learner": learner,
        "evidence": coaching.history_facts(learner, aa, exam),
    }
    if not request.json.get("confirm"):
        return payload
    if request.json["confirm"] != payload:
        abort(409, "Stats changed. Review the data again.")
    advice = ask(coaching.HISTORY, payload)
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        pref = prefs()
        pref.setdefault("advice", {})[exam] = advice
        c.execute(
            "INSERT OR REPLACE INTO prefs VALUES(?,?)", (g.email, json.dumps(pref))
        )
    return {"coach": advice}


@app.post("/api/coach/<id>")
def coach(id):
    a = get(id)
    if not a.get("finish"):
        abort(403)
    report = a["report"]
    earlier = [
        other
        for other in attempts()
        if other["id"] != id and other.get("finish") and other["finish"] <= a["start"]
    ]
    original = history().get(a["paper"])
    payload = {
        "history": profile(PAPERS, history(), earlier, BANK)[a["exam"]],
        "evidence": coaching.attempt_facts(a, BANK, original, earlier),
        "exam": a["exam"],
        "mode": a["mode"],
        "score": report["score"],
        "maximum": report["maximum"],
        "elapsed": report["elapsed"],
        "active": report["active"],
        "switches": report["switches"],
        "items": [
            [
                i + 1,
                BANK[r["id"]]["subject"],
                BANK[r["id"]]["kind"],
                r["status"],
                r["marks"],
                round(r["seconds"]),
                len(r["orders"]),
                r["delta"],
                BANK[r["id"]]["points"],
            ]
            for i, r in enumerate(report["rows"])
        ],
    }
    if not request.json.get("confirm"):
        return payload
    if request.json["confirm"] != payload:
        abort(409, "Stats changed. Review the new data first.")
    advice = ask(coaching.ATTEMPT, payload)
    with db():
        a["coach"] = advice
        put(a)
    return {"coach": advice}


if __name__ == "__main__":
    from waitress import serve

    serve(app, host="0.0.0.0", port=int(os.environ.get("PORT", "3000")), threads=8)
