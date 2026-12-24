#!/usr/bin/env python3
"""Validate catalogue data against the JSON schemas and invariants."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SLOTS = ["license", "agent_guidance", "contributing", "has_issues", "archived",
         "outside_merges_90d", "unassigned_bugs", "activity"]
DISCOVERY = {"slug", "url", "discovered_via", "added_at", "status", "status_checked_at", "slots"}
PRIVATE_KEYS = {"band", "latest_screen", "verdict", "priority", "notes", "next_action", "relationship", "exceptions"}


def load(name):
    return json.loads((ROOT / name).read_text())


def check_repos(records, errors):
    seen = set()
    for r in records:
        slug = r.get("slug", "?")
        if slug in seen:
            errors.append(f"duplicate slug: {slug}")
        seen.add(slug)
        if not set(r) <= DISCOVERY:
            errors.append(f"{slug}: unexpected top-level fields {set(r) - DISCOVERY}")
        slots = r.get("slots", {})
        if set(slots) != set(SLOTS):
            errors.append(f"{slug}: slots keys mismatch")
        if r.get("status") == "new" and any(v is not None for v in slots.values()):
            errors.append(f"{slug}: new record has non-null slots")
        for k, v in slots.items():
            if v is not None and not (isinstance(v, dict) and v.get("observed_at") and v.get("evidence")):
                errors.append(f"{slug}.{k}: slot needs value, observed_at, evidence")
        if PRIVATE_KEYS & set(r):
            errors.append(f"{slug}: private field in public catalogue {PRIVATE_KEYS & set(r)}")
        if PRIVATE_KEYS & set(slots):
            errors.append(f"{slug}: private slot in public catalogue")
        if "url" in r and not r["url"] == f"https://github.com/{slug}":
            errors.append(f"{slug}: url does not match slug")


def check_sources(sources, errors):
    for s in sources:
        if not s.get("name") or not s.get("url"):
            errors.append("source missing name/url")
        if s.get("status") == "unverified" and s.get("license") is not None:
            errors.append(f"source {s.get('name')}: unverified source should not claim a license")


def main():
    errors = []
    try:
        import jsonschema
    except ImportError:
        jsonschema = None
    repos = load("data/repos.json")
    sources = load("data/sources.json")
    if jsonschema:
        for rec in repos:
            jsonschema.validate(rec, load("schema/repo-record.schema.json"))
        for src in sources:
            jsonschema.validate(src, load("schema/sources.schema.json"))
    check_repos(repos, errors)
    check_sources(sources, errors)
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1
    print(f"OK: {len(repos)} repos, {len(sources)} sources")
    return 0


if __name__ == "__main__":
    sys.exit(main())
