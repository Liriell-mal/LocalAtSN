"""One-click launcher using the existing isolated Python; no installation."""
import argparse
import http.client
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from atsn.config import settings
from atsn.storage import read, write


def request(port, path, body=None, token=None):
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=2)
    try:
        headers = {"Content-Type": "application/json"}
        if token:
            headers["X-LocalAtSN-Token"] = token
        connection.request("GET" if body is None else "POST", path, None if body is None else json.dumps(body), headers)
        response = connection.getresponse()
        value = json.loads(response.read())
        if response.status != 200:
            raise RuntimeError(value.get("error", "LOCAL_REQUEST_FAILED"))
        return value
    finally:
        connection.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--stop", action="store_true")
    args = parser.parse_args()
    port = settings()["port"]
    live = None
    try:
        live = request(port, "/api/config")
        if live.get("application") != "LocalAtSN":
            raise RuntimeError("Another application occupies the configured port.")
    except (OSError, ValueError, http.client.HTTPException):
        pass
    if args.stop:
        if live:
            request(port, "/api/shutdown", {}, live["token"])
        print("LocalAtSN stopped." if live else "LocalAtSN is not running.")
        return
    if not live:
        work = ROOT / "work"
        work.mkdir(exist_ok=True)
        ready = work / "server-ready.json"
        ready.unlink(missing_ok=True)
        process = subprocess.Popen([sys.executable, "-I", "-B", "-S", str(ROOT / "run.py"), "serve", "--ready", str(ready)],
            cwd=ROOT, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline:
            if process.poll() is not None:
                raise RuntimeError("Server could not start. Check the port and local data folder.")
            if ready.is_file():
                break
            time.sleep(.1)
        else:
            process.terminate()
            raise RuntimeError("Local server did not start within 15 seconds.")
        live = request(port, "/api/config")
    url = f"http://127.0.0.1:{port}"
    print("LocalAtSN: " + url)
    if not args.no_browser:
        os.startfile(url)


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print("LocalAtSN: " + str(error), file=sys.stderr)
        raise SystemExit(1)
