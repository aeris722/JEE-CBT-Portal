"""Initialize a learner site. An owner can opt in to importing their results."""

import argparse
import hashlib
import hmac
import json
import os
import re
import secrets
import sqlite3
import tempfile
import time
import zipfile
from pathlib import Path

import requests

from host import CHUNK, admin_proof, bank_paths

ROOT = Path(__file__).resolve().parent
DATA = ROOT / ".private"
TRANSFER = DATA / "transfer-key.txt"


def prepare():
    if not TRANSFER.exists():
        with TRANSFER.open("x") as f:
            f.write(secrets.token_urlsafe(40) + "\n")
    TRANSFER.chmod(0o600)
    print("Activation key ready in .private/transfer-key.txt. Keep it private.")


def pack(data, archive):
    papers = json.loads((data / "papers.json").read_text())
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED, compresslevel=2) as z:
        for name in sorted(bank_paths(papers)):
            f = (
                ROOT / "static" / Path(name).name
                if name.startswith("logos/")
                else data / name
            )
            if f.is_symlink() or not f.is_file():
                raise ValueError("Expected source files are missing.")
            z.write(f, name)


def owner_results(data):
    with sqlite3.connect(
        (data / "orbit.sqlite").resolve().as_uri() + "?mode=ro", uri=True
    ) as db:
        owners = db.execute("SELECT email FROM users WHERE owner=1").fetchall()
    db.close()
    if len(owners) != 1:
        raise ValueError("A single local owner is required to transfer results.")
    results = json.loads((data / "history.json").read_text())
    papers = json.loads((data / "papers.json").read_text())
    if not results or set(results) != {p["id"] for p in papers}:
        raise ValueError("Results do not match the local papers.")
    fields = ("score", "maximum", "subjects", "rank", "air", "percentile", "kind")
    return {
        "owner": owners[0][0].strip().lower(),
        "history": {
            k: {field: row[field] for field in fields} for k, row in results.items()
        },
    }


def send(base, secret, data=DATA, session=None, *, with_owner_history=False):
    if not re.fullmatch(r"https://[A-Za-z0-9.-]+(?::[0-9]{1,5})?", base):
        raise ValueError("Supply an HTTPS origin without a path")
    s = session or requests.Session()
    challenge = secrets.token_hex(32)
    result = s.post(
        base + "/setup/proof",
        headers={"X-Lakshya-Challenge": challenge},
        timeout=15,
        allow_redirects=False,
    )
    expected = hmac.digest(secret.encode(), challenge.encode(), "sha256").hex()
    if result.status_code != 200 or not hmac.compare_digest(
        expected, result.json().get("proof", "")
    ):
        raise ValueError(
            "Host did not prove it has the activation key. No bank data sent."
        )
    payload = None
    if with_owner_history:
        payload = owner_results(data)
        if not hmac.compare_digest(
            admin_proof(secret, challenge, payload["owner"]),
            result.json().get("owner", ""),
        ):
            raise ValueError("Administrator does not match the owner. No data sent.")
    headers = {"Authorization": "Bearer " + secret}
    with tempfile.TemporaryFile() as f:
        pack(data, f)
        f.seek(0)
        digest = hashlib.sha256()
        offset = 0
        for chunk in iter(lambda: f.read(CHUNK), b""):
            r = s.post(
                base + "/setup/chunk/" + str(offset),
                headers=headers,
                data=chunk,
                timeout=90,
                allow_redirects=False,
            )
            offset += len(chunk)
            if r.status_code != 200 or r.json()["next"] != offset:
                raise RuntimeError("Upload failed. Restart the transfer to retry.")
            digest.update(chunk)
        headers["X-Lakshya-Digest"] = digest.hexdigest()
        r = s.post(
            base + "/setup/finish",
            headers=headers,
            json=payload,
            timeout=120,
            allow_redirects=False,
        )
        if r.status_code != 200 or not r.json().get("ready"):
            raise RuntimeError("Could not initialize the learner site.")
    for _ in range(15):
        r = s.get(base + "/healthz", timeout=10, allow_redirects=False)
        if r.status_code == 200 and r.json().get("ready"):
            assert (
                s.get(base + "/api/home", timeout=10, allow_redirects=False).status_code
                == 401
            )
            print("Shared site ready. Anonymous dashboard access blocked.")
            return
        time.sleep(1)
    raise RuntimeError("Bank delivered. Check service readiness.")


if __name__ == "__main__":
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--send", help="Approved shared HTTPS origin. Omit to prepare the one-time key."
    )
    parser.add_argument(
        "--with-owner-history",
        action="store_true",
        help="Import score history only when the site administrator matches the local owner.",
    )
    args = parser.parse_args()
    if args.send:
        send(
            args.send.rstrip("/"),
            TRANSFER.read_text().strip(),
            with_owner_history=args.with_owner_history,
        )
        TRANSFER.unlink()
    else:
        prepare()
