#!/usr/bin/env python3
"""Extract repository URLs from the source registry into new null-slot records.

Writes only discovery fields on the repo records: slug, url, discovered_via,
added_at, status (new), status_checked_at (null). Never touches non-null
evidence slots. Dry-run by default; pass --write to apply.
"""
import argparse
import json
import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SLOTS = ["license", "agent_guidance", "contributing", "has_issues", "archived",
         "outside_merges_90d", "unassigned_bugs", "activity", "band"]
# a "sources" entry may carry an explicit repo list once an adapter reads it
REPO_RE = re.compile(r"^https://github\.com/([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)/?$")


def existing_slugs(repos):
    return {r["slug"] for r in repos}


def new_record(slug, source_name, today):
    return {
        "slug": slug,
        "url": f"https://github.com/{slug}",
        "discovered_via": [source_name],
        "added_at": today,
        "status": "new",
        "status_checked_at": None,
        "slots": {k: None for k in SLOTS},
        "latest_screen": None,
    }


def candidates_from_sources(sources):
    """Yield (slug, source_name) from sources that define a repositories list."""
    for s in sources:
        for url in s.get("repositories", []) or []:
            m = REPO_RE.match(url)
            if m:
                yield m.group(1), s["name"]


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--write", action="store_true", help="apply changes to data/repos.json")
    a = p.parse_args(argv)
    repos = json.loads((ROOT / "data/repos.json").read_text())
    sources = json.loads((ROOT / "data/sources.json").read_text())
    have = existing_slugs(repos)
    today = date.today().isoformat()
    additions = []
    for slug, src in candidates_from_sources(sources):
        if slug in have:
            continue
        have.add(slug)
        additions.append(new_record(slug, src, today))
        print(f"add {slug} (from {src})")
    if not additions:
        print("no new repositories")
        return 0
    if a.write:
        repos.extend(additions)
        repos.sort(key=lambda r: r["slug"].lower())
        (ROOT / "data/repos.json").write_text(json.dumps(repos, indent=2) + "\n")
        print(f"wrote {len(additions)} records")
    else:
        print(f"dry-run: {len(additions)} records would be added (use --write)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
