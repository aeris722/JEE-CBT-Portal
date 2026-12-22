"""Render every question in the live CBT components using a temporary account."""

import json
import secrets
import shutil
import sqlite3
import tempfile
import threading
from pathlib import Path

from playwright.sync_api import sync_playwright
from werkzeug.security import generate_password_hash
from werkzeug.serving import WSGIRequestHandler, make_server

import app as web


class Quiet(WSGIRequestHandler):
    def log_request(self, *args):
        pass


def run(folder):
    web.app.config.update(PUBLIC_ORIGIN=None, SESSION_COOKIE_SECURE=False)
    web.DB = Path(folder) / "layout.db"
    web.init()
    password = secrets.token_urlsafe()
    with sqlite3.connect(web.DB) as c:
        c.execute(
            "INSERT INTO users VALUES(?,?,1)",
            ("layout@example.org", generate_password_hash(password)),
        )
    server = make_server("127.0.0.1", 0, web.app, threaded=True, request_handler=Quiet)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    endpoint = "http://127.0.0.1:" + str(server.server_port)
    problems = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=shutil.which("chromium"))
        page = browser.new_page(viewport={"width": 1366, "height": 768})
        page.on("pageerror", lambda err: problems.append(str(err)))
        page.set_default_timeout(12000)

        def post(path, **body):
            r = page.request.post(
                endpoint + "/api/" + path, headers={"X-Orbit": "1"}, data=body
            )
            assert r.ok, r.status
            return r.json()

        post("login", email="layout@example.org", password=password)
        for p in web.PAPERS:
            prepared = post("prepare", paper=p["id"], subject="All")
            a = post("start", draft=prepared["draft"], ack=True)
            page.goto(endpoint + "/#open/" + a["id"])
            page.wait_for_selector(".sheet")
            tall = max(
                range(len(p["items"])),
                key=lambda i: sum(
                    x[1]
                    for x in json.loads(
                        (
                            web.DATA / "views" / (p["items"][i]["id"] + ".json")
                        ).read_text()
                    )
                ),
            )
            for i, q in enumerate(p["items"]):
                if i:
                    page.locator(
                        '.palette [data-do="go:'
                        + str(i)
                        + '"],.tabs [data-do="go:'
                        + str(i)
                        + '"]'
                    ).first.evaluate("b=>b.click()")
                page.wait_for_selector('.stem[alt^="Question ' + str(i + 1) + ' ·"]')
                result = page.evaluate("""async () => {
                  const pane=document.querySelector(".qscroll");
                  const imgs=[...pane.querySelectorAll("img")];
                  await Promise.all(imgs.map(im=>im.decode()));
                  const rect=pane.querySelector(".sheet").getBoundingClientRect();
                  return [imgs.length,Math.ceil(rect.width-pane.clientWidth),Math.ceil(rect.height-pane.clientHeight)]
                }""")
                if (
                    result[0] != (5 if q["kind"] in ("single", "multiple") else 1)
                    or max(result[1:]) > 0
                ):
                    problems.append((q["id"], result))
                if i == tall:
                    page.screenshot(path="test-results/dense-" + p["id"][-4:] + ".png")
            print(
                p["name"],
                p["exam"],
                len(p["items"]),
                len(problems),
                "problems",
                flush=True,
            )
        browser.close()
    server.shutdown()
    assert not problems, problems[:15]


if __name__ == "__main__":
    Path("test-results").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir="test-results") as folder:
        run(folder)
