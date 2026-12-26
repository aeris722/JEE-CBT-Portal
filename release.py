"""Build an encrypted, account-specific local copy, with no attempts, sessions, API keys or access codes."""

import os
import sqlite3
import tempfile
import zipfile
from pathlib import Path

import pyzipper
from werkzeug.security import check_password_hash

import app


def build(target):
    os.umask(0o077)
    target = Path(target)
    code = (app.DATA / "owner-access.txt").read_text().strip()
    with sqlite3.connect(app.DB) as c:
        account = c.execute(
            "SELECT email,password,owner FROM users WHERE owner=1"
        ).fetchone()
    if not account or not check_password_hash(account[1], code):
        raise RuntimeError("Owner invitation required")
    with tempfile.TemporaryDirectory(dir=target.parent) as td:
        fresh = Path(td) / "orbit.sqlite"
        previous = app.DB
        app.DB = fresh
        app.init()
        app.DB = previous
        with sqlite3.connect(fresh) as c:
            c.execute("INSERT INTO users VALUES(?,?,?)", account)
            c.commit()
            c.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        private = Path(td) / "private.zip"
        with pyzipper.AESZipFile(
            private, "w", compression=pyzipper.ZIP_DEFLATED, encryption=pyzipper.WZ_AES
        ) as z:
            z.setpassword(code.encode())
            z.setencryption(pyzipper.WZ_AES, nbits=256)
            for f in [fresh, app.DATA / "papers.json", app.DATA / "history.json"]:
                z.write(f, ".private/" + f.name)
            for f in sorted((app.DATA / "bank").glob("*.png")):
                z.write(f, ".private/bank/" + f.name)
            for f in sorted((app.DATA / "views").glob("*.json")):
                z.write(f, ".private/views/" + f.name)
        with zipfile.ZipFile(target, "w") as z:
            for path in [
                "index.html",
                "app.py",
                "coaching.py",
                "engine.py",
                "runtime.txt",
                "launcher.py",
                "LOCAL.md",
                "Start-Windows.cmd",
            ]:
                z.write(path, "Lakshya/" + path)
            for f in Path("static").rglob("*"):
                if f.is_file():
                    z.write(f, "Lakshya/" + f.as_posix())
            z.write(private, "Lakshya/private.zip")
            for name in ["Import-audit.md", "Question-index.csv"]:
                z.write(target.parent / name, "Lakshya/" + name)
    print(target, target.stat().st_size, "bytes")


if __name__ == "__main__":
    import sys

    build(sys.argv[1])
