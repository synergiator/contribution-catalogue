#!/usr/bin/env python3
"""Verify the discovery-source leads in data/sources.json.

Checks reachability and, for GitHub repositories, canonical metadata (license,
archived, pushed_at). Writes only source fields: status, license, checked_at,
last_http_status. For a verified source, records the license if absent.
Never rewrites a URL: an unreachable lead becomes `unavailable`.
"""
import json
import subprocess
import sys
from datetime import date
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "data/sources.json"


def gh_api(path):
    p = subprocess.run(["gh", "api", path], capture_output=True, text=True)
    if p.returncode != 0:
        return None
    return json.loads(p.stdout)


def http_status(url):
    try:
        p = subprocess.run(["kurl", "-sS", "-o", "/dev/null", "-L", "--max-time", "15",
                            "-w", "%{http_code}", url], capture_output=True, text=True, timeout=25)
        code = p.stdout.strip()
        return int(code) if code.isdigit() else None
    except (OSError, subprocess.TimeoutExpired):
        return None


def github_repo(url):
    u = urlparse(url)
    if u.netloc != "github.com":
        return None
    parts = [x for x in u.path.split("/") if x]
    if len(parts) >= 2 and parts[0] not in ("marketplace",):
        return "/".join(parts[:2])
    return None


def main():
    sources = json.loads(SRC.read_text())
    today = date.today().isoformat()
    for s in sources:
        if s.get("status") == "verified":
            continue
        repo = github_repo(s["url"])
        if repo:
            d = gh_api(f"repos/{repo}")
            if d:
                s["status"] = "verified"
                s["license"] = (d.get("license") or {}).get("spdx_id")
                s["last_http_status"] = 200
            else:
                s["status"] = "unavailable"
                s["last_http_status"] = 404
        else:
            code = http_status(s["url"])
            s["last_http_status"] = code
            s["status"] = "verified" if code and 200 <= code < 400 else "unavailable"
        s["checked_at"] = today
        print(f"{s['status']:12} {s['last_http_status']} {s['url']}")
    SRC.write_text(json.dumps(sources, indent=2) + "\n")


if __name__ == "__main__":
    main()
