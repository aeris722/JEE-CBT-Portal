"""Production entry point for a preloaded bank or a new, isolated learner site."""

import hashlib
import hmac
import json
import os
import re
import sqlite3
import tempfile
import threading
import zipfile
from pathlib import Path

from flask import Flask, abort, request
from werkzeug.security import generate_password_hash

CHUNK = 4 * 1024 * 1024
MAX_PACKAGE = 450 * 1024 * 1024


def railway_pending(actions):
    # No installation, login or data routes until the deployment is configured.
    service = Flask("lakshya_pending", static_folder=None)
    message = "Lakshya setup is pending. " + " ".join(actions)
    print(message, flush=True)

    @service.get("/")
    def index():
        return service.response_class(message, mimetype="text/plain")

    @service.get("/healthz")
    def health():
        return {"ready": False, "configurationPending": True}

    return service


def configure_railway():
    # Railway injects these variables for the attached volume and public domain.
    # Never fall back to container-local storage for accounts or test results.
    actions = []
    mounted = (
        os.getenv("RAILWAY_VOLUME_MOUNT_PATH") == "/data" and Path("/data").is_dir()
    )
    if not mounted:
        actions.append("Attach a Railway volume at /data.")
    domain = os.getenv("RAILWAY_PUBLIC_DOMAIN", "")
    if not re.fullmatch(r"[a-zA-Z0-9.-]+", domain):
        actions.append("Generate a public domain in Railway Networking.")
    base = Path("/data/lakshya")
    if os.getuid() == 0:
        # The volume starts root-owned. Only prepare our own directory as root.
        if mounted:
            base.mkdir(mode=0o700, exist_ok=True)
            if base.is_symlink():
                raise RuntimeError("Invalid data directory.")
            os.chown(base, 1000, 1000)
        os.setgroups([])
        os.setgid(1000)
        os.setuid(1000)
    if mounted and not os.access(base, os.W_OK | os.X_OK):
        actions.append("Set RAILWAY_RUN_UID=0 to initialize the volume.")
    installed = mounted and (base / "learners" / "papers.json").is_file()
    if not installed and not all(
        os.getenv(k)
        for k in ("LAKSHYA_ADMIN_EMAIL", "LAKSHYA_ADMIN_CODE", "LAKSHYA_TRANSFER_KEY")
    ):
        actions.append("Add the private setup variables in Railway.")
    if actions:
        return railway_pending(actions)
    os.environ["LAKSHYA_DATA_DIR"] = str(base / "learners")
    os.environ["LAKSHYA_ORIGIN"] = "https://" + domain


def bank_paths(papers):
    paths = {"papers.json", "logos/nta.png", "logos/iitd.png"}
    for paper in papers:
        for item in paper["items"]:
            qid = item["id"]
            if not re.fullmatch(r"[A-Za-z0-9_-]{1,100}", qid):
                raise ValueError("Invalid question id")
            paths.add("bank/" + qid + ".png")
            paths.add("views/" + qid + ".json")
            if item["solution"]:
                paths.add("bank/" + qid + "-s.png")
    return paths


def admin_proof(key, challenge, email):
    message = f"lakshya-owner:{challenge}:{email}".encode()
    return hmac.digest(key.encode(), message, "sha256").hex()


def install(archive, target, email, password, history):
    # Build the new volume next to its final path, then publish atomically.
    if target.exists():
        raise FileExistsError("Refusing to overwrite a workspace")
    with tempfile.TemporaryDirectory(dir=target.parent) as td:
        stage = Path(td) / "ready"
        stage.mkdir(mode=0o700)
        with zipfile.ZipFile(archive) as z:
            if (
                sum(f.file_size for f in z.infolist()) > MAX_PACKAGE
                or z.getinfo("papers.json").file_size > 4_000_000
            ):
                raise ValueError("Bank is too large")
            papers = json.loads(z.read("papers.json"))
            if history and set(history) != {p["id"] for p in papers}:
                raise ValueError("Results do not match the imported papers.")
            paths = bank_paths(papers)
            if (
                not papers
                or set(z.namelist()) != paths
                or len(paths) != len(z.namelist())
            ):
                raise ValueError("Unexpected bank files")
            for name in paths:
                dest = stage / name
                dest.parent.mkdir(exist_ok=True)
                dest.write_bytes(z.read(name))
        (stage / "history.json").write_text(json.dumps(history))
        with sqlite3.connect(stage / "orbit.sqlite") as c:
            c.execute(
                "CREATE TABLE users(email TEXT PRIMARY KEY,password TEXT,owner INT NOT NULL DEFAULT 0)"
            )
            c.execute(
                "INSERT INTO users VALUES(?,?,1)",
                (email, generate_password_hash(password)),
            )
        c.close()
        stage.rename(target)


def setup_site(target, key, email, password):
    if (
        not re.fullmatch(r"[A-Za-z0-9_-]{40,100}", key)
        or not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email)
        or not 16 <= len(password) <= 128
        or password == key
    ):
        raise ValueError(
            "Configure the activation key, admin email and a distinct 16–128 character admin code."
        )
    target.parent.mkdir(parents=True, exist_ok=True)
    installing = threading.Lock()
    service = Flask("lakshya_setup", static_folder=None)
    service.config["MAX_CONTENT_LENGTH"] = CHUNK
    # Keep the upload off Railway's small persistent disk. Extract onto the
    # volume so the final rename remains atomic even across filesystems.
    staging = None if os.getenv("RAILWAY_PROJECT_ID") else target.parent
    archive = tempfile.TemporaryFile(dir=staging)  # noqa: SIM115 — spans multiple requests

    @service.get("/")
    def index():
        return "Lakshya · Waiting for the administrator to finish setup."

    @service.get("/healthz")
    def health():
        return {"ready": False}

    @service.post("/setup/proof")
    def proof():
        challenge = request.headers.get("X-Lakshya-Challenge", "")
        if not re.fullmatch(r"[a-f0-9]{64}", challenge) or target.exists():
            abort(404)
        return {
            "proof": hmac.digest(key.encode(), challenge.encode(), "sha256").hex(),
            "owner": admin_proof(key, challenge, email),
        }

    @service.before_request
    def verify():
        if request.endpoint not in ("upload", "finish"):
            return
        if target.exists() or not hmac.compare_digest(
            request.headers.get("Authorization", "").encode(),
            ("Bearer " + key).encode(),
        ):
            abort(404)

    @service.post("/setup/chunk/<int:offset>")
    def upload(offset):
        content = request.get_data()
        if not content or offset + len(content) > MAX_PACKAGE:
            abort(413)
        with installing:
            if target.exists() or (offset and archive.seek(0, os.SEEK_END) != offset):
                abort(409)
            if not offset:
                archive.seek(0)
                archive.truncate()
            archive.write(content)
        return {"next": offset + len(content)}

    @service.post("/setup/finish")
    def finish():
        history = {}
        if request.get_data():
            payload = request.get_json()
            if not isinstance(payload, dict) or payload.get("owner") != email:
                abort(403)
            history = payload.get("history")
            if not isinstance(history, dict) or not history:
                abort(400)
        with installing:
            if target.exists() or not archive.seek(0, os.SEEK_END):
                abort(409)
            archive.seek(0)
            sha = hashlib.sha256()
            for chunk in iter(lambda: archive.read(CHUNK), b""):
                sha.update(chunk)
            if sha.hexdigest() != request.headers.get("X-Lakshya-Digest"):
                abort(400)
            try:
                install(archive, target, email, password, history)
            except (zipfile.BadZipFile, ValueError, KeyError, TypeError):
                abort(400)
            archive.close()
        return {"ready": True}

    return service


def create_service():
    if os.getenv("RAILWAY_PROJECT_ID"):
        pending = configure_railway()
        if pending is not None:
            return pending
    target = Path(
        os.getenv("LAKSHYA_DATA_DIR", Path(__file__).resolve().parent / ".private")
    )
    if (target / "papers.json").is_file():
        from app import app

        return app
    if not os.environ.get("LAKSHYA_DATA_DIR") or not (
        os.environ.get("LAKSHYA_ORIGIN") or os.environ.get("RENDER_EXTERNAL_URL")
    ):
        raise RuntimeError(
            "Mount a prepared private bank, or configure a new shared site."
        )
    if target.exists():
        raise RuntimeError("Use an unused subdirectory for the new shared site.")
    initial = setup_site(
        target,
        os.environ.pop("LAKSHYA_TRANSFER_KEY", ""),
        os.environ.pop("LAKSHYA_ADMIN_EMAIL", "").lower().strip(),
        os.environ.pop("LAKSHYA_ADMIN_CODE", "").strip(),
    )

    def dispatch(environ, start_response):
        if (target / "papers.json").is_file():
            from app import app

            return app(environ, start_response)
        return initial(environ, start_response)

    return dispatch


if __name__ == "__main__":
    from waitress import serve

    os.umask(0o077)
    serve(
        create_service(), host="0.0.0.0", port=int(os.getenv("PORT", "3000")), threads=8
    )
