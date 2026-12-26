"""Exercise the complete learner deployment in an isolated local container."""

import argparse
import os
import secrets
import subprocess
import tempfile
import time
from pathlib import Path

import requests

from publish_bank import DATA, owner_results, send

ORIGIN = "https://learners.example.org"


class Loopback(requests.Session):
    """Route all simulated deployment traffic exclusively to the local port."""

    def __init__(self, url):
        super().__init__()
        self.trust_env = False
        self.url = url

    def request(self, method, url, **kwargs):
        assert url.startswith(ORIGIN + "/")
        kwargs["allow_redirects"] = False
        kwargs.setdefault("timeout", 10)
        return super().request(method, self.url + url[len(ORIGIN) :], **kwargs)


def docker(*args, env=None):
    return subprocess.check_output(["docker", *args], text=True, env=env).strip()


def run(temp, railway=False):
    secret, code, guest_code = (secrets.token_urlsafe(40) for _ in range(3))
    results = owner_results(DATA)
    admin = results["owner"] if railway else "admin@example.org"
    history = results["history"] if railway else {}
    guest = "guest8374@gmail.com"
    env = {
        "LAKSHYA_ADMIN_CODE": code,
        "LAKSHYA_ADMIN_EMAIL": admin,
        "LAKSHYA_TRANSFER_KEY": secret,
        "PORT": "3131",
    }
    if railway:
        env.update(
            RAILWAY_PROJECT_ID="simulated-project",
            RAILWAY_VOLUME_MOUNT_PATH="/data",
            RAILWAY_PUBLIC_DOMAIN=ORIGIN.removeprefix("https://"),
        )
        mount = "/data"
        target = temp / "lakshya" / "learners"
        options = [
            "--user=0:0",
            "--cap-add=SETUID",
            "--cap-add=SETGID",
            "--cap-add=CHOWN",
            "--cap-add=DAC_OVERRIDE",
            "--memory=500m",
        ]
    else:
        env.update(RENDER_EXTERNAL_URL=ORIGIN, LAKSHYA_DATA_DIR="/var/data/learners")
        mount = "/var/data"
        target = temp / "learners"
        options = []
    cid = docker(
        "run",
        "--detach",
        "--read-only",
        "--cap-drop=ALL",
        *options,
        "--security-opt=no-new-privileges",
        "--tmpfs",
        "/tmp:rw,noexec,nosuid,size=300m"
        if railway
        else "/tmp:rw,noexec,nosuid,size=64m",
        "-p",
        "127.0.0.1::3131",
        "-v",
        str(temp) + ":" + mount,
        *["--env=" + k for k in env],
        "lakshya-private:learners",
        env=os.environ | env,
    )
    try:

        def open_container():
            address = "http://" + docker("port", cid, "3131/tcp")
            assert address.startswith("http://127.0.0.1:")
            session = Loopback(address)
            for _ in range(50):
                try:
                    if session.get(ORIGIN + "/healthz").ok:
                        return session
                except requests.RequestException:
                    pass
                time.sleep(0.2)
            raise RuntimeError("Missing health check")

        site = open_container()
        if railway:
            status = docker("exec", cid, "cat", "/proc/1/status")
            assert "Uid:\t1000\t1000\t1000\t1000" in status
        assert not site.get(ORIGIN + "/healthz").json()["ready"]
        assert site.post(ORIGIN + "/setup/chunk/0", data=b"bad").status_code == 404
        try:
            send(ORIGIN, "wrong", session=site)
        except ValueError:
            pass
        else:
            raise AssertionError("Rejected proof required")
        if not railway:
            try:
                send(ORIGIN, secret, session=site, with_owner_history=True)
            except ValueError as error:
                assert "does not match the owner" in str(error)
            else:
                raise AssertionError(
                    "A different administrator must not receive results."
                )
        send(ORIGIN, secret, session=site, with_owner_history=railway)
        if railway:
            size = sum(p.stat().st_blocks * 512 for p in temp.rglob("*"))
            assert size < 500_000_000
            print(f"Persistent volume use after install: {size:,} bytes")
        assert (target / "history.json").is_file()
        assert not (target / "owner-access.txt").exists()
        assert not (target / "transfer-key.txt").exists()
        assert (target / "secret").read_bytes() != (DATA / "secret").read_bytes()
        assert site.get(ORIGIN + "/exam-logo/nta").status_code == 200
        assert site.post(ORIGIN + "/setup/chunk/0", data=b"bad").status_code == 403

        def post(client, path, **data):
            return client.post(
                ORIGIN + "/api/" + path,
                json=data,
                headers={
                    "X-Orbit": "1",
                    "Origin": ORIGIN,
                    "Sec-Fetch-Site": "same-origin",
                },
            )

        def login(client, email, password):
            r = post(client, "login", email=email, password=password)
            assert r.ok and "Secure" in r.headers["Set-Cookie"]
            client.headers["Cookie"] = "orbit=" + r.cookies["orbit"]

        login(site, admin, code)
        h = site.get(ORIGIN + "/api/home").json()
        assert h["owner"] and h["history"] == history and len(h["papers"]) == 22
        if railway:
            assert len(h["history"]) == 22
        link = post(site, "invite", email=guest).json()["invite"]
        person = Loopback(site.url)
        assert post(
            person, "register", email=guest, password=guest_code, invite=link
        ).ok
        assert (
            post(
                person, "register", email=guest, password=guest_code, invite=link
            ).status_code
            == 403
        )
        login(person, guest, guest_code)
        home = person.get(ORIGIN + "/api/home").json()
        assert (
            not home["owner"]
            and not home["history"]
            and not home["attempts"]
            and "members" not in home
        )
        assert sum(p["count"] for p in home["papers"]) == 1413
        sample = "AQ." + secrets.token_urlsafe(32)
        assert post(person, "gemini-key", account=guest, apiKey=sample).ok
        assert not site.get(ORIGIN + "/api/home").json()["hasGeminiKey"]
        prepared = post(
            person, "prepare", paper=home["papers"][0]["id"], subject="Physics"
        ).json()
        identifier = post(person, "start", draft=prepared["draft"], ack=True).json()[
            "id"
        ]
        route = ORIGIN + "/api/attempt/" + identifier
        assert site.get(route).status_code == 404
        q = person.get(route).json()["questions"][0]
        assert "key" not in q
        assert person.get(
            ORIGIN + "/api/media/" + identifier + "/" + q["id"] + "/views"
        ).ok
        docker("restart", "-t", "2", cid)
        site = open_container()
        assert site.get(ORIGIN + "/healthz").json()["ready"]
        person = Loopback(site.url)
        login(person, guest, guest_code)
        assert person.get(route).ok
        restored = person.get(ORIGIN + "/api/home").json()
        assert not restored["history"] and restored["hasGeminiKey"]
        assert sample not in str(restored)
        assert post(person, "gemini-key", account=guest, remove=True).ok
        login(site, admin, code)
        assert site.get(ORIGIN + "/api/home").json()["history"] == history
        assert post(site, "access", operation="pause", email=guest).ok
        assert person.get(route).status_code == 401
        print(
            "Learner deployment, bank isolation, registration, sign-in, exam, persistent storage and revocation passed."
        )
    finally:
        docker("rm", "-f", cid)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--railway", action="store_true")
    args = parser.parse_args()
    Path("test-results").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=Path("test-results").resolve()) as temp:
        run(Path(temp), railway=args.railway)
