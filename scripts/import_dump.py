#!/usr/bin/env python3
"""Import GitHub repository entries from a Synergiator discovery dump.

The dump (general_catalogue.json) is a list of entries with `url`, `kind`
(repository / discovery_source / unresolved_project), pass provenance and an
editorial openui shortlist flag. Only GitHub `repository` entries become
target records; discovery sources, unresolved projects and non-GitHub URLs are
reported and skipped. The editorial shortlist is not stored here (private).

Dry-run by default; --write applies. `--tag` names the discovered_via value.
"""
import argparse
import json
import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SLOTS = ["license", "agent_guidance", "contributing", "has_issues", "archived",
         "outside_merges_90d", "unassigned_bugs", "activity"]
GH = re.compile(r"^https://github\.com/([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)/?$")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("dump", help="path to general_catalogue.json or its directory")
    ap.add_argument("--tag", default="synergiator-catalogue-dump")
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args(argv)
    p = Path(a.dump)
    if p.is_dir():
        p = p / "general_catalogue.json"
    entries = json.loads(p.read_text())
    target = ROOT / "data/repos"
    existing = {f.relative_to(target).with_suffix("").as_posix(): f for f in target.glob("*/*.json")}
    today = date.today().isoformat()
    added, updated = [], []
    skipped = {"non_github": 0, "not_repository": 0, "invalid": 0}
    for e in entries:
        if e.get("kind") != "repository":
            skipped["not_repository"] += 1
            continue
        m = GH.match(e.get("url", ""))
        if not m:
            skipped["non_github"] += 1
            continue
        slug = m.group(1).rstrip("/")
        if slug in existing:
            rec = json.loads(existing[slug].read_text())
            if a.tag not in rec["discovered_via"]:
                rec["discovered_via"].append(a.tag)
                updated.append((slug, rec))
        else:
            added.append((slug, {
                "slug": slug,
                "url": f"https://github.com/{slug}",
                "discovered_via": [a.tag],
                "added_at": today,
                "status": "new",
                "status_checked_at": None,
                "slots": {k: None for k in SLOTS},
            }))
    if a.write:
        for slug, rec in added + updated:
            out = target / f"{slug}.json"
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(json.dumps(rec, indent=2) + "\n")
    print(f"entries={len(entries)} new={len(added)} known={len(updated)} skipped={skipped}")
    if not a.write:
        print("dry-run (use --write)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
