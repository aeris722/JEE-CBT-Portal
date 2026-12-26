import base64
import sqlite3

import pytest
from werkzeug.security import generate_password_hash

import app as web
from engine import grade


def post(c, path, **body):
    return c.post("/api/" + path, json=body, headers={"X-Orbit": "1"})


@pytest.fixture
def clients(tmp_path, monkeypatch):
    monkeypatch.setattr(web, "DB", tmp_path / "test.db")
    web.init()

    def login(mail, owner):
        with sqlite3.connect(web.DB) as db:
            db.execute(
                "INSERT INTO users VALUES(?,?,?)",
                (mail, generate_password_hash("test-only"), owner),
            )
        c = web.app.test_client()
        assert post(c, "login", email=mail, password="test-only").status_code == 200
        return c

    return login("a@example.org", 1), login("b@example.org", 0)


def begin(c, p, subject="All"):
    prep = post(c, "prepare", paper=p["id"], subject=subject)
    assert prep.status_code == 200, prep.json
    id = post(c, "start", draft=prep.json["draft"], ack=True).json["id"]
    return c.get("/api/attempt/" + id).json


def state(a, answers):
    return {
        "current": a["ids"][0],
        "answers": answers,
        "pending": {},
        "review": a["ids"][:1],
        "visits": [],
    }


def test_clear_practice_only(clients):
    owner, other = clients
    owner_test = begin(owner, web.PAPERS[0], "Physics")
    peer_test = begin(other, web.PAPERS[0], "Physics")
    original = owner.get("/api/home").json
    args = {
        "email": original["email"],
        "password": "test-only",
        "attemptIds": [owner_test["id"]],
    }

    def clear(**changes):
        return post(owner, "clear-practice", **(args | changes))

    assert (
        post(
            other,
            "clear-practice",
            email="b@example.org",
            password="test-only",
            attemptIds=[peer_test["id"]],
        ).status_code
        == 403
    )
    assert clear().status_code == 409
    assert (
        post(
            owner,
            "attempt/" + owner_test["id"],
            revision=0,
            submit=True,
            state=state(owner_test, {}),
        ).status_code
        == 200
    )
    assert clear(password="bad").status_code == 403
    assert clear(email="b@example.org").status_code == 403
    assert clear(attemptIds=[]).status_code == 409
    assert clear().json == {"removed": 1}
    result = owner.get("/api/home").json
    assert not result["attempts"] and result["history"] == original["history"]
    assert result["prefs"] == original["prefs"]
    assert other.get("/api/attempt/" + peer_test["id"]).status_code == 200


def test_late_ranks(clients, tmp_path, monkeypatch):
    import json

    owner, other = clients
    initial = owner.get("/api/home").json["history"]
    first, second = list(initial)[:2]
    for pid in (first, second):
        initial[pid].update(rank=None, air=None)
    monkeypatch.setattr(web, "DATA", tmp_path)
    path = tmp_path / "history.json"
    path.write_text(json.dumps(initial))
    rows = {pid: initial[pid] | {"rank": 12, "air": 15} for pid in (first, second)}
    args = {"email": "a@example.org", "history": rows}
    assert post(other, "owner-ranks", **args).status_code == 403
    assert (
        post(owner, "owner-ranks", **(args | {"email": "b@example.org"})).status_code
        == 403
    )
    rows[second]["percentile"] = 1.25
    assert post(owner, "owner-ranks", **args).status_code == 409
    assert json.loads(path.read_text()) == initial
    rows[second]["percentile"] = initial[second]["percentile"]
    assert post(owner, "owner-ranks", **args).json == {"updated": 2}
    assert post(owner, "owner-ranks", **args).json == {"updated": 0}
    assert owner.get("/api/home").json["history"] == initial | rows
    assert not other.get("/api/home").json["history"]
    rows[first]["air"] = 17
    assert post(owner, "owner-ranks", **args).status_code == 409


def test_private_learner_report(clients):
    owner, learner = clients
    before = owner.get("/api/home").json["history"]
    p = web.PAPERS[0]
    result = {
        "score": 30,
        "maximum": p["maximum"],
        "subjects": [8, 9, 13],
        "rank": 10,
        "air": 10,
        "percentile": 80.2,
        "kind": p["name"].split()[0],
    }
    pdf = b"%PDF-1.4\n% sample\n%%EOF"
    data = {
        "email": "b@example.org",
        "history": {p["id"]: result},
        "pdf": base64.b64encode(pdf).decode(),
    }
    assert post(learner, "learner-report", **data).status_code == 403
    for address in ["a@example.org", "missing@example.org"]:
        assert (
            post(owner, "learner-report", **(data | {"email": address})).status_code
            == 404
        )
    result["score"] += 1
    assert post(owner, "learner-report", **data).status_code == 400
    result["score"] -= 1
    assert post(owner, "learner-report", **data).json["papers"] == 1
    assert post(owner, "learner-report", **data).status_code == 200
    changed = {p["id"]: dict(result, rank=11)}
    assert (
        post(owner, "learner-report", **(data | {"history": changed})).status_code
        == 409
    )
    dashboard = learner.get("/api/home").json
    assert dashboard["hasReport"] and dashboard["history"] == data["history"]
    assert dashboard["profile"][p["exam"]]["subjects"]["Physics"]["model"]["n"] == 1
    assert learner.get("/api/my-report.pdf").data == pdf
    assert owner.get("/api/home").json["history"] == before
    assert owner.get("/api/my-report.pdf").status_code == 404
    other = web.app.test_client()
    assert other.get("/api/my-report.pdf").status_code == 401
    with sqlite3.connect(web.DB) as conn:
        conn.execute(
            "INSERT INTO users VALUES(?,?,0)",
            ("c@example.org", generate_password_hash("other")),
        )
    assert (
        post(other, "login", email="c@example.org", password="other").status_code == 200
    )
    assert not other.get("/api/home").json["history"]
    assert other.get("/api/my-report.pdf?email=b@example.org").status_code == 404


def test_all_papers(clients):
    c, b = clients
    assert not b.get("/api/home").json["history"]
    assert len(c.get("/api/home").json["history"]) == len(web.PAPERS)
    for p in web.PAPERS:
        a = begin(c, p)
        path = "attempt/" + a["id"]
        assert len(a["questions"]) == p["count"]
        assert all(
            not {"key", "solution", "issues", "challenge"} & q.keys()
            for q in a["questions"]
        )
        m = "/api/media/" + a["id"] + "/" + a["ids"][0] + "/"
        assert (
            c.get(m + "q").data.startswith(b"\x89PNG")
            and c.get(m + "s").status_code == 403
        )
        assert b.get(m + "q").status_code == b.get("/api/" + path).status_code == 404
        answers = {
            q["id"]: q["key"]
            .split("..")[0]
            .split("|")[0]
            .replace(",", "")
            .removesuffix(".00")
            for q in p["items"]
        }
        s = state(a, answers)
        assert post(c, path, revision=0, state=s).json["revision"] == 1
        assert post(c, path, revision=0, state=s).status_code == 409
        assert c.get("/api/" + path).json["state"] == s
        res = post(c, path, state=s, revision=1, submit=True).json["report"]
        assert res["score"] == res["maximum"] == p["maximum"]
        assert c.get(m + "s").status_code == 200 and b.get(m + "s").status_code == 404
        assert post(b, path, revision=1, state=s, submit=True).status_code == 404
        assert not b.get("/api/home").json["attempts"]
        for subject in web.SUBJECTS:
            drill = begin(c, p, subject)
            assert drill["id"] != a["id"]
            assert drill["mode"] == "Subject" and drill["minutes"] == 60
            subset = {
                q["id"]: answers[q["id"]] for q in p["items"] if q["subject"] == subject
            }
            assert drill["ids"] == list(subset)
            response = post(
                c,
                "attempt/" + drill["id"],
                revision=0,
                state=state(drill, subset),
                submit=True,
            )
            assert response.status_code == 200
            result = response.json["report"]
            assert result["maximum"] == result["score"] == p["maximum"] // 3
            assert all(row["status"] == "correct" for row in result["rows"])


def test_deadline(clients, monkeypatch):
    c, _ = clients
    a = begin(c, web.PAPERS[0], "Chemistry")
    assert a["minutes"] == 60
    monkeypatch.setattr(web, "now", lambda: a["deadline"] + 1)
    r = post(
        c,
        "attempt/" + a["id"],
        state=state(a, {a["ids"][0]: "A"}),
        revision=0,
        submit=True,
    ).json
    assert (
        r["finish"] == a["deadline"]
        and r["report"]["score"] == 0
        and r["report"]["maximum"] == 100
    )


def test_rules():
    q = {"key": "A,B,C", "kind": "multiple", "points": 4, "penalty": -2}
    assert [grade(q, v)[1] for v in ("", "A", "AB", "ACD", "ABC")] == [0, 1, 2, -2, 4]
    q.update(key="2.44..2.45", kind="numeric")
    assert grade(q, "2.445")[1] == 4 and grade(q, "2.46")[1] == -2
    q.update(key="6.33|6.34")
    assert grade(q, "6.335")[1] == -2
    q.update(issues=["dispute"])
    assert grade(q, "1")[0] == "ungraded"


def test_custom_pools(clients):
    c, other = clients
    p = web.PAPERS[0]

    def custom(pool, count, client=c, ai=False):
        return post(
            client,
            "prepare",
            exam=p["exam"],
            subject="All",
            minutes=15,
            count=count,
            pool=pool,
            ai=ai,
        )

    assert custom("mistakes", 1).status_code == 400
    a = begin(c, p, "Mathematics")
    qid = a["ids"][0]
    wrong = next(v for v in "ABCD" if v != web.BANK[qid]["key"])
    st = state(a, {qid: wrong})
    st["visits"] = [
        {"id": qid, "time": 0, "at": 0, "changes": 1, "answer": web.BANK[qid]["key"]},
        {"id": qid, "time": 0, "at": 0, "changes": 1, "answer": wrong},
    ]
    report = post(c, "attempt/" + a["id"], revision=0, state=st, submit=True).json[
        "report"
    ]
    assert report["score"] == -1 and report["rows"][0]["delta"] == -5
    assert custom("mistakes", 1, other).status_code == 400
    for pool, count in [
        ("mistakes", 1),
        ("skipped", 24),
        ("unattempted", 75),
        ("all", 30),
    ]:
        d = custom(pool, count).json["draft"]
        assert post(other, "start", draft=d, ack=True).status_code == 404
        id = post(c, "start", draft=d, ack=True).json["id"]
        test = c.get("/api/attempt/" + id).json
        assert len(set(test["ids"])) == count
        if pool == "mistakes":
            assert test["ids"] == [qid]
        if pool in ["skipped", "unattempted"]:
            assert qid not in test["ids"]
        if pool == "all":
            assert sum(q["kind"] == "single" for q in test["questions"]) == 24
            assert all(
                sum(q["subject"] == s for q in test["questions"]) == 10
                for s in web.SUBJECTS
            )
    assert post(other, "coach/" + a["id"]).status_code == 404


def test_provider_boundary(clients, monkeypatch):
    import json

    c, b = clients

    def plan():
        return post(
            c,
            "prepare",
            exam="Advanced",
            subject="All",
            count=18,
            minutes=45,
            pool="all",
            ai=True,
        ).json

    config = plan()
    assert post(b, "balance", draft=config["draft"]).status_code == 404
    assert post(c, "balance", draft=config["draft"]).status_code == 400
    assert post(c, "balance", draft=config["draft"], apiKey="bad").status_code == 400

    def stub(prompt, payload):
        assert "@" not in str(payload) and "key" not in str(payload)
        if "groups" not in payload:
            return "Three study suggestions"
        return json.dumps(
            [
                i
                for group in payload["groups"]
                for i, d in group["candidates"][: group["take"]]
            ]
        )

    monkeypatch.setattr(web, "ask", stub)
    d = post(c, "balance", draft=config["draft"]).json["draft"]
    id = post(c, "start", draft=d, ack=True).json["id"]
    path = "attempt/" + id
    a = c.get("/api/" + path).json
    assert len(set(a["ids"])) == 18
    assert post(c, "coach/" + id).status_code == 403
    post(c, path, submit=True, state=state(a, {}), revision=0)
    payload = post(c, "coach/" + id).json
    assert post(c, "coach/" + id, confirm={"changed": True}).status_code == 409
    assert (
        post(c, "coach/" + id, confirm=payload).json["coach"]
        == "Three study suggestions"
    )
    assert c.get("/api/" + path).json["coach"] == "Three study suggestions"
    monkeypatch.setattr(web, "ask", lambda *args: "[]")
    assert post(c, "balance", draft=config["draft"]).status_code == 400


def test_coaching_evidence():
    import json

    import coaching

    history = {}
    coaching.trend(history, "Advanced", [100 * 90 / 180, 100 * 153 / 204])
    assert "+25.0 percentage points" in history["F1"]["detail"]
    bank = {
        name: {"subject": "Physics", "points": 4, "kind": "single"}
        for name in ("a", "b", "c")
    }
    report = {
        "score": -1,
        "maximum": 8,
        "rows": [
            {"id": "a", "status": "ungraded", "marks": 0},
            {
                "id": "b",
                "status": "wrong",
                "seconds": 112,
                "marks": -1,
                "orders": [1, 2],
                "delta": -5,
            },
            {
                "id": "c",
                "status": "blank",
                "seconds": 0,
                "marks": 0,
                "orders": [],
                "delta": 0,
            },
        ],
    }
    facts = coaching.attempt_facts({"report": report, "paper": None}, bank, None, [])
    assert "1 wrong" in facts["F2"]["detail"] and "1 blank" in facts["F2"]["detail"]
    assert "-5 marks net" in facts["F4"]["detail"]
    reply = json.dumps(
        {
            "headline": "Review changes",
            "findings": [
                {"evidence": "F5", "interpretation": "Check your first answer."}
            ],
            "experiment": "Rework the flagged question.",
            "measure": "Track net marks.",
        }
    )
    finding = coaching.parse(reply, facts)["findings"][0]
    assert finding["question"] == 2 and "112s" in finding["detail"]


def test_account_keys(clients, monkeypatch):
    import secrets

    owner, guest = clients
    path = "gemini-key"
    account = "a@example.org"
    key, replacement = ("AQ." + secrets.token_urlsafe() for _ in range(2))
    assert post(guest, path, account=account, apiKey=key).status_code == 409
    assert post(owner, path, account=account, apiKey=key).json == {"hasGeminiKey": True}
    assert not guest.get("/api/home").json["hasGeminiKey"]
    assert post(owner, path, account=account, apiKey="invalid").status_code == 400
    assert post(owner, "logout").status_code == 200
    fresh = web.app.test_client()
    assert post(fresh, "login", email=account, password="test-only").status_code == 200
    data = fresh.get("/api/home").json
    assert data["hasGeminiKey"] and key not in str(data)
    with sqlite3.connect(web.DB) as db:
        stored = db.execute(
            "SELECT encrypted FROM gemini_keys WHERE email=?", (account,)
        ).fetchone()[0]
        assert key.encode() not in stored
        db.execute("INSERT INTO gemini_keys VALUES(?,?)", ("b@example.org", stored))
    sent = []

    def provider(*args, **kwargs):
        sent.append(kwargs["headers"]["x-goog-api-key"])
        raise web.requests.Timeout()

    monkeypatch.setattr(web.requests, "post", provider)
    payload = post(fresh, "analysis/Main").json
    assert post(fresh, "analysis/Main", confirm=payload).status_code == 502
    assert post(fresh, path, account=account, apiKey=replacement).status_code == 200
    assert post(fresh, "analysis/Main", confirm=payload).status_code == 502
    assert post(fresh, path, account=account, remove=True).json == {
        "hasGeminiKey": False
    }
    assert post(fresh, "analysis/Main", confirm=payload).status_code == 400
    assert (
        post(
            guest, "analysis/Main", confirm=post(guest, "analysis/Main").json
        ).status_code
        == 400
    )
    assert sent == [key, replacement]


def test_gemini_only(clients, monkeypatch):
    import json
    import secrets

    owner, _ = clients
    path = "analysis/Main"
    payload = post(owner, path).json
    calls = []
    analysis = {
        "headline": "Check the recent shift",
        "findings": [
            {"evidence": "F1", "interpretation": "Compare with prior papers."}
        ],
        "experiment": "Retake the same paper.",
        "measure": "Compare marks under the same conditions.",
    }
    result = {"status": 200, "finish": "STOP", "reply": json.dumps(analysis)}
    key = "AQ." + secrets.token_urlsafe()

    class Response:
        @property
        def status_code(self):
            return result["status"]

        def json(self):
            return {
                "candidates": [
                    {
                        "finishReason": result["finish"],
                        "content": {
                            "parts": [
                                {"text": "not visible", "thought": True},
                                {"text": result.get("reply", "Study plan")},
                            ]
                        },
                    }
                ]
            }

    def fake(url, headers, json, timeout, allow_redirects):
        assert url.startswith(
            "https://generativelanguage.googleapis.com/v1beta/models/gemini-"
        )
        assert url.endswith(":generateContent") and key not in url
        assert headers == {"x-goog-api-key": key}
        assert not allow_redirects
        assert "@" not in str(json) and key not in str(json)
        calls.append(json)
        return Response()

    monkeypatch.setattr(web.requests, "post", fake)
    for invalid in ["", None, {}, "sk-" + secrets.token_urlsafe(), "AQ.bad", "AIza123"]:
        assert post(owner, path, apiKey=invalid, confirm=payload).status_code == 400
    assert not calls
    advice = post(owner, path, apiKey=key, confirm=payload).json["coach"]
    assert advice["findings"][0]["detail"] == payload["evidence"]["F1"]["detail"]
    assert calls[0]["generationConfig"]["responseSchema"]["type"] == "OBJECT"
    assert "7-day" not in calls[0]["systemInstruction"]["parts"][0]["text"]
    for bad in ["Day 1: Practice", json.dumps(analysis).replace("F1", "F999")]:
        result["reply"] = bad
        assert post(owner, path, apiKey=key, confirm=payload).status_code == 502
    assert owner.get("/api/home").json["prefs"]["advice"]["Main"] == advice
    assert json.loads(calls[0]["contents"][0]["parts"][0]["text"]) == payload
    assert key not in str(owner.get("/api/home").json)
    for code, expected in [(403, 400), (429, 429), (500, 502)]:
        result["status"] = code
        assert post(owner, path, apiKey=key, confirm=payload).status_code == expected
    result.update(status=200, finish="SAFETY")
    assert post(owner, path, apiKey=key, confirm=payload).status_code == 502
    result.update(finish="STOP", reply=key)
    assert post(owner, path, apiKey=key, confirm=payload).status_code == 502
    assert key not in str(owner.get("/api/home").json)
    draft = post(
        owner,
        "prepare",
        exam="Main",
        subject="All",
        count=12,
        minutes=30,
        pool="all",
        ai=True,
    ).json
    picks = [
        i
        for group in draft["payload"]["groups"]
        for i, _ in group["candidates"][: group["take"]]
    ]
    key = "AIza" + secrets.token_urlsafe(32)[:35]
    result["reply"] = json.dumps(picks + [picks[0]])
    assert post(owner, "balance", apiKey=key, draft=draft["draft"]).status_code == 502
    result["reply"] = json.dumps(picks)
    assert (
        post(owner, "gemini-key", account="a@example.org", apiKey=key).status_code
        == 200
    )
    assert post(owner, "balance", draft=draft["draft"]).status_code == 200
    assert calls[-1]["generationConfig"]["responseMimeType"] == "application/json"


def test_private_link_through_proxy(clients, monkeypatch):
    public = "https://orbit.example.org"
    backend = "http://127.0.0.1:3000"
    monkeypatch.setitem(web.app.config, "PUBLIC_ORIGIN", public)
    c = web.app.test_client()
    headers = {"X-Orbit": "1", "Origin": public, "Sec-Fetch-Site": "same-origin"}
    account = {"email": "a@example.org", "password": "test-only"}

    def login(body=account, **overrides):
        return c.post(
            "/api/login", base_url=backend, json=body, headers=headers | overrides
        )

    for other in ["null", backend, "http://orbit.example.org", public + ".invalid"]:
        rejected = login(Origin=other, **{"X-Forwarded-Host": "orbit.example.org"})
        assert rejected.status_code == 403
        assert "Set-Cookie" not in rejected.headers
    assert login(**{"Sec-Fetch-Site": "cross-site"}).status_code == 403
    assert login(**{"X-Orbit": ""}).status_code == 403
    assert login(account | {"password": "incorrect"}).status_code == 401
    assert c.get("/api/home", base_url=backend).status_code == 401
    signed_in = login()
    assert signed_in.status_code == 200
    cookie = signed_in.headers["Set-Cookie"]
    assert all(flag in cookie for flag in ["Secure", "HttpOnly", "SameSite=Lax"])
    assert c.get("/api/home", base_url=backend).json["history"]
    assert (
        c.post("/api/logout", base_url=backend, headers=headers, json={}).status_code
        == 200
    )
    assert c.get("/api/home", base_url=backend).status_code == 401


def test_direct_login_without_proxy(clients, monkeypatch):
    monkeypatch.setitem(web.app.config, "PUBLIC_ORIGIN", None)
    c = web.app.test_client()
    headers = {"X-Orbit": "1", "Origin": "http://localhost"}
    data = {"email": "b@example.org", "password": "test-only"}
    result = c.post("/api/login", headers=headers, json=data)
    assert result.status_code == 200 and "Secure" not in result.headers["Set-Cookie"]
    headers["Origin"] = "https://example.org"
    assert c.post("/api/login", headers=headers, json=data).status_code == 403


def test_locked_down():
    c = web.app.test_client()
    for url in ["/api/home", "/api/attempt/1", "/api/media/a/b/q", "/api/media/a/b/s"]:
        assert c.get(url).status_code == 401
    for path in [
        "/.private/history.json",
        "/.private/owner-access.txt",
        "/static/../.private/papers.json",
        "/app.py",
    ]:
        assert c.get(path).status_code == 404
    assert c.post("/api/start", json={}).status_code == 403
    assert post(c, "start").status_code == 401
    assert post(c, "exchange", code="no-session").status_code == 403


def test_personalization(clients):
    owner, guest = clients
    for exam in ["Main", "Advanced"]:
        a = owner.get("/api/home").json["profile"][exam]
        b = guest.get("/api/home").json["profile"][exam]
        assert len(a["historical_rows_total_max_P_C_M_percentile"]) == 11
        assert a["subjects"]["Physics"]["model"]["n"] == 11
        assert not b["subjects"]["Physics"]["model"]
        assert not b["historical_rows_total_max_P_C_M_percentile"]
    p = web.PAPERS[0]["id"]
    post(owner, "preferences", id=p, status="Done")
    assert not guest.get("/api/home").json["prefs"]["status"]


def test_retention_schedule():
    from engine import review_queue

    def record(day, status):
        return {
            "finish": day * 86400,
            "report": {"rows": [{"id": "q", "status": status}]},
        }

    a = [record(1, "wrong"), record(1, "correct")]
    assert not review_queue(a, 86400)["q"]["ready"]
    assert review_queue(a, 86400 * 2)["q"]["ready"]
    a.append(record(2, "correct"))
    assert review_queue(a, 86400 * 3)["q"]["due"] == 86400 * 5
    a.extend([record(5, "correct"), record(12, "correct"), record(26, "correct")])
    assert review_queue(a, 86400 * 26) == {}
    assert review_queue(a + [record(27, "partial")], 86400 * 27)["q"]["stage"] == 0


def test_coach_history(clients, monkeypatch):
    c, b = clients
    payload = post(c, "analysis/Main").json
    assert len(payload["learner"]["historical_rows_total_max_P_C_M_percentile"]) == 11
    assert not post(b, "analysis/Main").json["learner"][
        "historical_rows_total_max_P_C_M_percentile"
    ]
    assert post(c, "analysis/Main", confirm=payload).status_code == 400
    assert post(b, "analysis/Main", confirm=payload).status_code == 409
    monkeypatch.setattr(web, "ask", lambda prompt, data: "Your plan")
    assert post(c, "analysis/Main", confirm=payload).json["coach"] == "Your plan"
    assert c.get("/api/home").json["prefs"]["advice"]["Main"] == "Your plan"
    assert "advice" not in b.get("/api/home").json["prefs"]


def test_google_account_boundary(clients, monkeypatch):
    import base64
    import hashlib
    from urllib.parse import parse_qs, urlsplit

    monkeypatch.setattr(web, "SSO", True)
    monkeypatch.setattr(web, "SUPA", "https://example.supabase.co")
    client = web.app.test_client()
    for address, verified, result in [
        ("other@example.org", True, 403),
        ("a@example.org", False, 403),
        ("a@example.org", True, 403),
        ("b@example.org", True, 200),
    ]:
        params = parse_qs(urlsplit(post(client, "google").json["url"]).query)
        assert params["provider"] == ["google"]

        def exchange(
            url,
            headers,
            json,
            timeout,
            params=params,
            address=address,
            verified=verified,
        ):
            proof = (
                base64.urlsafe_b64encode(
                    hashlib.sha256(json["code_verifier"].encode()).digest()
                )
                .decode()
                .rstrip("=")
            )
            assert params["code_challenge"] == [proof]

            class Response:
                ok = True

                def json(self):
                    return {
                        "user": {
                            "email": address,
                            "email_confirmed_at": "today",
                            "app_metadata": {"provider": "google"},
                            "identities": [
                                {
                                    "provider": "google",
                                    "identity_data": {
                                        "email": address,
                                        "email_verified": verified,
                                    },
                                }
                            ],
                        }
                    }

            return Response()

        monkeypatch.setattr(web.requests, "post", exchange)
        assert post(client, "exchange", code="one-time").status_code == result
        assert post(client, "exchange", code="one-time").status_code == 403
    assert client.get("/api/home").json["history"] == {}


def test_registration_and_sync(clients, monkeypatch):
    owner, guest = clients
    new = web.app.test_client()
    email = "candidate12@gmail.com"
    assert post(guest, "invite", email=email).status_code == 403
    assert post(owner, "invite", email="a@example.org").status_code == 400
    invitation = post(owner, "invite", email=email).json["invite"]
    credentials = {"email": email, "password": "personal-test-code"}
    assert (
        post(
            new,
            "register",
            email="a@example.org",
            password="replacement-code",
            invite=invitation,
        ).status_code
        == 403
    )
    assert post(new, "register", **credentials, invite=invitation).status_code == 200
    assert post(new, "register", **credentials, invite=invitation).status_code == 403
    assert post(owner, "invite", email=email).status_code == 409
    assert (
        post(
            new,
            "preferences",
            id="account",
            name="Tester",
            picture="data:text/plain,bad",
        ).status_code
        == 400
    )
    assert (
        post(new, "preferences", id="account", name="Tester", owner=True).status_code
        == 200
    )
    other_device = web.app.test_client()
    assert post(other_device, "login", **credentials).status_code == 200
    data = other_device.get("/api/home").json
    assert (
        data["prefs"]["name"] == "Tester" and not data["owner"] and not data["history"]
    )
    assert not owner.get("/api/home").json["prefs"].get("name")
    paper = web.PAPERS[0]["id"]
    ranks = {"id": paper, "ranks": [None, 1, 2, 3]}
    assert post(guest, "preferences", **ranks).status_code == 403
    assert post(owner, "preferences", **ranks).status_code == 200
    assert not new.get("/api/home").json["prefs"].get("ranks")
    inv = post(owner, "invite", email="candidate34@gmail.com").json["invite"]
    t = web.now()
    monkeypatch.setattr(web, "now", lambda: t + 86401)
    assert (
        post(
            new,
            "register",
            email="candidate34@gmail.com",
            password="long-test-code",
            invite=inv,
        ).status_code
        == 403
    )


def test_separate_images(clients):
    owner, guest = clients
    a = begin(owner, web.PAPERS[0])
    for q in a["questions"]:
        path = f"/api/media/{a['id']}/{q['id']}/views"
        assert guest.get(path).status_code == 404
        images = owner.get(path).json
        assert len(images) == (5 if q["kind"] in ("single", "multiple") else 1)
        assert all(
            w > 0 and h > 0 and data.startswith("iVBOR") for w, h, data in images
        )


def test_invitation_lifecycle(clients):
    owner, guest = clients
    person = "invited333@gmail.com"
    client = web.app.test_client()
    assert "members" not in guest.get("/api/home").json
    for operation in ("cancel", "pause", "resume"):
        assert (
            post(guest, "access", email=person, operation=operation).status_code == 403
        )
    assert (
        post(owner, "access", email="a@example.org", operation="pause").status_code
        == 404
    )
    org = post(owner, "invite", email=person).json
    assert any(
        row["email"] == person and row["status"] == "Invited" for row in org["members"]
    )
    assert org["invite"] not in str(owner.get("/api/home").json)
    assert post(owner, "access", email=person, operation="cancel").status_code == 200
    login = {"email": person, "password": "my-private-test-code"}
    assert post(client, "register", invite=org["invite"], **login).status_code == 403
    token = post(owner, "invite", email=person).json["invite"]
    assert (
        post(client, "register", email=person, password=token, invite=token).status_code
        == 400
    )
    assert post(client, "register", invite=token, **login).status_code == 200
    attempt = begin(client, web.PAPERS[0], "Physics")
    other = web.app.test_client()
    assert post(other, "login", **login).status_code == 200
    assert post(owner, "access", email=person, operation="pause").status_code == 200
    assert client.get("/api/home").status_code == 401
    assert other.get("/api/attempt/" + attempt["id"]).status_code == 401
    assert post(other, "login", **login).status_code == 403
    assert post(owner, "access", email=person, operation="resume").status_code == 200
    assert client.get("/api/home").status_code == 401
    assert post(client, "login", **login).status_code == 200
    assert client.get("/api/attempt/" + attempt["id"]).status_code == 200
    assert "members" not in client.get("/api/home").json
