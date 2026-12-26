"""Exercise the real UI on a separate, short-lived database."""

import json
import secrets
import shutil
import sqlite3
import tempfile
import threading
from pathlib import Path

from playwright.sync_api import expect, sync_playwright
from werkzeug.security import generate_password_hash
from werkzeug.serving import WSGIRequestHandler, make_server

import app as web


def simulated_gemini(url, **kwargs):
    assert url == web.GEMINI_URL
    assert kwargs["headers"]["x-goog-api-key"] == "AQ." + "x" * 40
    payload = json.loads(kwargs["json"]["contents"][0]["parts"][0]["text"])
    assert payload["evidence"]["F1"]
    reply = {
        "headline": "Check the latest result",
        "findings": [
            {
                "evidence": "F1",
                "interpretation": "Compare with the previous score. <b>Test</b>",
            }
        ],
        "experiment": "Try a matching timed set.",
        "measure": "Compare the marks lost to penalties.",
    }
    response = web.requests.Response()
    response.status_code = 200
    response._content = json.dumps(
        {
            "candidates": [
                {
                    "finishReason": "STOP",
                    "content": {"parts": [{"text": json.dumps(reply)}]},
                }
            ]
        }
    ).encode()
    return response


web.requests.post = simulated_gemini


class Quiet(WSGIRequestHandler):
    def log_request(self, *args):
        pass


dest = Path("test-results")
dest.mkdir(exist_ok=True)
with tempfile.TemporaryDirectory(dir=dest) as td, sync_playwright() as pw:
    web.DB = Path(td) / "practice.db"
    web.app.config.update(PUBLIC_ORIGIN=None, SESSION_COOKIE_SECURE=False)
    web.init()
    password = secrets.token_urlsafe()
    with sqlite3.connect(web.DB) as db:
        db.execute(
            "INSERT INTO users VALUES(?,?,1)",
            ("test@example.org", generate_password_hash(password)),
        )
    server = make_server("127.0.0.1", 0, web.app, threaded=True, request_handler=Quiet)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    browser = pw.chromium.launch(
        executable_path=shutil.which("chromium"), headless=True
    )
    pg = browser.new_page(viewport={"width": 1440, "height": 960})
    pg.set_default_timeout(4500)
    errors = []
    pg.on("pageerror", lambda e: (errors.append(str(e)), print("JS", str(e))))
    pg.on("console", lambda m: print(m.text[:120]) if m.type == "error" else None)

    def do(name):
        pg.locator(f'[data-do="{name}"]:visible').first.click()

    def shot(name):
        pg.screenshot(path=dest / (name + ".png"))

    def click(txt):
        pg.get_by_role("button", name=txt, exact=True).first.click()

    def start():
        do("instructions")
        pg.check("#ack")
        do("start")
        pg.wait_for_selector(".stem")
        assert (
            pg.locator(".stem").evaluate(
                "async img => {await img.decode();return img.naturalWidth}"
            )
            > 100
        )

    def submit():
        do("submit")
        do("confirm")
        pg.wait_for_selector("#rf")

    try:
        pg.goto("http://127.0.0.1:" + str(server.server_port))
        pg.wait_for_selector("#login")
        shot("login")
        pg.fill("[name=email]", "test@example.org")
        pg.fill("[name=password]", password)
        click("Sign in")
        pg.wait_for_selector(".graph")
        pg.wait_for_timeout(300)
        shot("home")
        do("settings")
        pg.fill("[name=name]", "Test candidate")
        pg.set_input_files("#avatarFile", "static/iitd.png")
        pg.wait_for_selector("#pic img")
        click("Save profile")
        pg.wait_for_selector(".identity img")
        pg.reload()
        expect(pg.locator(".identity b")).to_have_text("Test candidate")
        pg.wait_for_selector("#pic img")
        pg.fill("[name=apiKey]", "AQ." + "x" * 40)
        do("revealKey")
        expect(pg.locator("#geminiKey")).to_have_attribute("type", "text")
        do("revealKey")
        expect(pg.locator("#geminiKey")).to_have_attribute("type", "password")
        click("Save key")
        pg.wait_for_selector('[data-do="clearKey"]')
        pg.reload()
        expect(pg.locator(".keyState")).to_have_text("Key saved")
        assert pg.evaluate("""() => ![JSON.stringify(localStorage), JSON.stringify(sessionStorage), document.body.innerHTML]
          .some(s => s.includes("AQ." + "x".repeat(40)))""")
        shot("settings")
        do("analytics")
        do("historyAI")
        expect(pg.locator("#ai input[name=apiKey]")).to_have_count(0)
        click("Send to Gemini")
        expect(pg.locator(".coachFindings")).to_contain_text("<b>Test</b>")
        expect(pg.locator(".coachFindings b")).to_have_count(0)
        pg.reload()
        expect(pg.locator(".coachNext")).to_contain_text("matching timed set")
        do("settings")
        do("clearKey")
        expect(pg.locator(".keyState")).to_have_text("Optional")
        pg.fill("#invite [name=email]", "guest123@gmail.com")
        click("Create invitation")
        invite = pg.locator("#inviteCode").input_value()
        invitation_link = pg.locator("#inviteLink").input_value()
        assert invitation_link.endswith("#join=" + invite)
        do("close")
        do("analytics")
        pg.wait_for_selector(".triple")
        shot("analytics")
        pg.locator(".content details.card summary").first.click()
        pg.locator("[data-do^='rank:']").first.click()
        pg.fill("#rankEntry [name=r1]", "12")
        click("Save ranks")
        pg.wait_for_selector(".rankPair svg:nth-of-type(1)")
        expect(pg.locator("#rankMode")).to_have_value("entered")
        do("papers")
        pg.wait_for_selector(".paper")
        shot("papers")
        for exam in ["Main", "Advanced"]:
            p = next(
                p for p in web.PAPERS if p["exam"] == exam and p["date"] == "2026-04-26"
            )
            do("paper:" + p["id"])
            do("prepare:" + p["id"] + ":All")
            start()
            shot(exam)
            original_width = pg.locator(".stem").bounding_box()["width"]
            do("plus")
            assert pg.locator(".stem").bounding_box()["width"] > original_width
            do("fit")
            assert abs(pg.locator(".stem").bounding_box()["width"] - original_width) < 2
            do("palette")
            expect(pg.locator(".examRight")).not_to_be_visible()
            do("palette")
            expect(pg.locator(".examRight")).to_be_visible()
            if exam == "Main":
                pg.click("input[value=B]")
                expect(pg.locator("input[value=B]")).to_be_checked()
                pg.click("input[value=B]")
                expect(pg.locator("input[value=B]")).not_to_be_checked()
            pg.check("input[value=B]")
            do("mark")
            pg.wait_for_selector('.st4[data-do="go:0"]')
            expect(pg.locator("#sync")).to_have_text("Saved")
            pg.reload()
            pg.wait_for_selector('.pnum.st4[data-do="go:0"]')
            do("go:0")
            expect(pg.locator("input[value=B]")).to_be_checked()
            do("clear")
            expect(pg.locator("input[value=B]")).not_to_be_checked()
            pg.check("input[value=B]")
            do("mark")
            if exam == "Advanced":
                do("go:4")
                pg.check("input[value=A]")
                pg.check("input[value=C]")
                do("save")
                do("go:8")
            else:
                do("go:20")
            pg.wait_for_selector("#num")
            do("key:9")
            do("key:.")
            do("key:0")
            do("save")
            submit()
            expect(pg.locator(".metric strong").first).to_contain_text(
                "/ " + str(p["maximum"])
            )
            shot("report")
            do("detail:0")
            pg.wait_for_selector("dialog img.source")
            do("bookmark:0")
            expect(pg.locator('[data-do="bookmark:0"]')).to_have_text("Unsave")
            do("close")
            do("coach")
            pg.wait_for_selector("#ai")
            pg.fill("#ai [name=apiKey]", "invalid")
            click("Send to Gemini")
            expect(pg.locator("dialog [role=status]")).to_contain_text("valid Gemini")
            pg.fill("#ai [name=apiKey]", "AQ." + "x" * 40)
            pg.uncheck("#ai [name=remember]")
            click("Send to Gemini")
            expect(pg.locator(".coachNext")).to_contain_text("matching timed set")
            do("coach")
            expect(pg.locator("#ai [name=apiKey]")).to_have_value("")
            do("close")
            do("retake")
            start()
            do("exit")
            do("leave")
            pg.wait_for_selector(".resume")
            do("papers")
            pg.wait_for_selector(".paper")
        do("practice")
        pg.select_option("[name=pool]", "saved")
        pg.fill("[name=count]", "1")
        click("Prepare practice")
        start()
        submit()
        do("saved")
        pg.wait_for_selector("table")
        # Subject-only attempt, temporarily disconnected, then a server deadline.
        do("papers")
        p = web.PAPERS[0]
        do("paper:" + p["id"])
        do("prepare:" + p["id"] + ":Chemistry")
        start()
        expect(pg.locator(".palette button")).to_have_count(25)
        expect(pg.locator("#sync")).to_have_text("Saved")
        pg.context.set_offline(True)
        pg.check("input[value=A]")
        do("save")
        expect(pg.locator("#sync")).to_have_text("Not synced")
        pg.context.set_offline(False)
        expect(pg.locator("#sync")).to_have_text("Saved")
        pg.reload()
        pg.wait_for_selector('button.st2[data-do="go:0"]')
        assert (
            pg.locator(".stem").evaluate(
                "async img => {await img.decode();return img.naturalWidth}"
            )
            > 100
        )
        expect(pg.locator("#sync")).to_have_text("Saved")
        previous = web.now
        web.now = lambda: previous() + 3601
        pg.reload()
        pg.wait_for_selector("#rf")
        expect(pg.locator(".metric strong").first).to_contain_text("/ 100")
        web.now = previous
        do("practice")
        pg.select_option("[name=exam]", "Advanced")
        pg.fill("[name=count]", "18")
        pg.check("[name=ai]")
        click("Prepare practice")
        pg.wait_for_selector("#ai")
        shot("consent")
        do("close")
        pg.uncheck("[name=ai]")
        pg.fill("[name=minutes]", "1")
        click("Prepare practice")
        start()
        expect(pg.locator("#sync")).to_have_text("Saved")
        previous = web.now
        web.now = lambda: previous() + 61
        pg.evaluate("() => {const real = Date.now; Date.now = () => real() + 61000}")
        pg.wait_for_selector("#rf")
        expect(pg.locator(".metric strong").first).to_contain_text("0 /")
        web.now = previous
        pg.reload()
        pg.wait_for_selector("#rf")
        do("overview")
        pg.wait_for_selector(".graph")
        pg.set_viewport_size({"width": 390, "height": 844})
        shot("mobile")
        do("menu")
        pg.locator("aside nav [data-do=analytics]").click()
        pg.wait_for_selector('[data-do^="drill:"]')
        pg.locator('[data-do^="drill:"]').first.click()
        pg.wait_for_selector("[data-do=instructions]")
        do("close")
        do("menu")
        do("logout")
        pg.wait_for_selector("#login")
        pg.goto(
            "http://127.0.0.1:" + str(server.server_port) + "/?test=join#join=" + invite
        )
        pg.wait_for_selector("[data-do=generateCode]")
        assert invite not in pg.url
        pg.fill("[name=email]", "guest123@gmail.com")
        assert pg.locator("[name=invite]").input_value() == invite
        do("generateCode")
        assert len(pg.locator("[name=password]").input_value()) == 24
        do("showCode")
        expect(pg.locator("[name=password]")).to_have_attribute("type", "password")
        click("Create account")
        pg.wait_for_selector(".graph")
        do("menu")
        do("analytics")
        pg.wait_for_selector("#root h1")
        expect(pg.locator(".rankPair")).to_have_count(0)
        do("menu")
        do("settings")
        pg.wait_for_selector("#account")
        expect(pg.locator("#invite")).to_have_count(0)
        assert not errors, errors
        print("Browser checks passed")
    except Exception:
        shot("error")
        raise
    finally:
        browser.close()
        server.shutdown()
