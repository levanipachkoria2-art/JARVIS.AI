import json
import os
import sys
import time
import urllib.request
from pathlib import Path

REPO = "levanipachkoria2-art/JARVIS.AI"
BRANCH = "jarvis-live-updates"
API = f"https://api.github.com/repos/{REPO}/contents/plugins?ref={BRANCH}"
ROOT = Path(os.environ.get("JARVIS_HOME", Path(__file__).resolve().parent))
PLUGIN_DIR = ROOT / "plugins"
LOG_DIR = ROOT / "logs"
LOG_DIR.mkdir(parents=True, exist_ok=True)
PLUGIN_DIR.mkdir(parents=True, exist_ok=True)
INTERVAL = 60

def log(message):
    stamp = time.strftime("%Y-%m-%d %H:%M:%S")
    with (LOG_DIR / "updater.log").open("a", encoding="utf-8") as f:
        f.write(f"[{stamp}] {message}\n")

def request(url):
    req = urllib.request.Request(url, headers={"User-Agent": "JARVIS-Live-Updater/1.0", "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=20) as response:
        return response.read()

def sync_once():
    entries = json.loads(request(API).decode("utf-8"))
    remote = {}
    for item in entries:
        name = item.get("name", "")
        if item.get("type") == "file" and name.startswith("remote_") and name.endswith(".py"):
            remote[name] = item["download_url"]

    for name, url in remote.items():
        content = request(url)
        target = PLUGIN_DIR / name
        temp = target.with_suffix(".py.download")
        if target.exists() and target.read_bytes() == content:
            continue
        temp.write_bytes(content)
        temp.replace(target)
        log(f"Updated plugin: {name}")

def main():
    log("Updater started")
    while True:
        try:
            sync_once()
        except Exception as exc:
            log(f"Update check failed: {type(exc).__name__}: {exc}")
        time.sleep(INTERVAL)

if __name__ == "__main__":
    main()
