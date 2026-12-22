"""Private portable launch. The encrypted payload contains no previous sessions."""

import getpass
import os
import subprocess
import sys
import tempfile
import threading
import venv
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
os.chdir(ROOT)
os.umask(0o077)


def unpack(password):
    import pyzipper

    with (
        tempfile.TemporaryDirectory(dir=ROOT) as folder,
        pyzipper.AESZipFile(ROOT / "private.zip") as bundle,
    ):
        bundle.setpassword(password.encode())
        for file in bundle.namelist():
            if not file.startswith(".private/") or ".." in file or "\\" in file:
                raise ValueError("Invalid archive path")
        try:
            bundle.extractall(folder)
        except RuntimeError as exc:
            raise SystemExit(
                "Unable to unlock the data. Check the private access code."
            ) from exc
        (Path(folder) / ".private").rename(ROOT / ".private")


def launch():
    if tuple(sys.version_info[:2]) < (3, 10):
        raise SystemExit("Please install Python 3.10 or later.")
    exe = (
        ROOT
        / ".orbit-venv"
        / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    )
    if "--ready" not in sys.argv:
        if not exe.exists():
            print("Preparing Lakshya. This needs an internet connection on first use.")
            venv.create(ROOT / ".orbit-venv", with_pip=True)
        marker = exe.parent / ".orbit-installed"
        if not marker.exists():
            subprocess.run(
                [
                    str(exe),
                    "-m",
                    "pip",
                    "install",
                    "--disable-pip-version-check",
                    "-r",
                    "runtime.txt",
                ],
                check=True,
            )
            marker.touch()
        raise SystemExit(
            subprocess.call([str(exe), str(Path(__file__).resolve()), "--ready"])
        )
    if not (ROOT / ".private").exists():
        unpack(
            getpass.getpass(
                "Paste your private Lakshya access code to unlock the bank (input hidden): "
            ).strip()
        )
    from waitress import create_server

    from app import app

    server = create_server(app, host="127.0.0.1", port=3000, threads=6)
    url = "http://127.0.0.1:3000/"
    print(
        "Lakshya is running on this computer at",
        url,
        "Keep this window open. Press Ctrl+C to stop.",
        flush=True,
    )
    threading.Timer(1, webbrowser.open, args=(url,)).start()
    server.run()


if __name__ == "__main__":
    launch()
