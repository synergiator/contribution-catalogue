#!/usr/bin/env python3
"""Write changes made in a local SQLite session back to the plain JSON files.

The JSON files are the source of truth. SQLite is a convenience scratchpad
built by build_sqlite.py; this script projects edits made in its `repos`,
`slots` and `sources` tables back to data/repos/<owner>/<repo>.json and
data/sources.json, validating every record first.

Usage: python3 scripts/dump_sqlite.py [--db PATH] [--write]
Dry-run by default; --write applies and reports changed paths.
"""
import argparse
import json
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SLOTS = ["license", "agent_guidance", "contributing", "has_issues", "archived",
         "outside_merges_90d", "unassigned_bugs", "activity"]
PRIVATE_KEYS = {"band", "latest_screen", "verdict", "priority", "notes", "next_action", "relationship", "exceptions"}


def row_to_record(row, slot_rows):
    slug, url, discovered_via, added_at, status, status_checked_at = row
    slots = {k: None for k in SLOTS}
    for name, value, observed_at, evidence in slot_rows:
        if name not in SLOTS:
            continue
        slots[name] = {"value": json.loads(value), "observed_at": observed_at, "evidence": evidence}
    return {
        "slug": slug,
        "url": url,
        "discovered_via": json.loads(discovered_via),
        "added_at": added_at,
        "status": status,
        "status_checked_at": status_checked_at,
        "slots": slots,
    }


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--db", default=str(ROOT / "catalogue.sqlite"))
    p.add_argument("--write", action="store_true")
    a = p.parse_args(argv)
    if not Path(a.db).exists():
        print(f"no sqlite file at {a.db}; nothing to dump")
        return 0
    db = sqlite3.connect(a.db)
    repos = db.execute("SELECT slug,url,discovered_via,added_at,status,status_checked_at FROM repos ORDER BY slug").fetchall()
    slot_rows = db.execute("SELECT slug,name,value,observed_at,evidence FROM slots").fetchall()
    by_slug = {}
    for s in slot_rows:
        by_slug.setdefault(s[0], []).append(s[1:])
    try:
        import jsonschema
        schema = json.loads((ROOT / "schema/repo-record.schema.json").read_text())
    except ImportError:
        jsonschema, schema = None, None
    errors, changed = [], []
    target = ROOT / "data/repos"
    existing = {p.relative_to(target).with_suffix("").as_posix(): p for p in target.glob("*/*.json")}
    for row in repos:
        rec = row_to_record(row, by_slug.get(row[0], []))
        if PRIVATE_KEYS & set(rec):
            errors.append(f"{rec['slug']}: private key in record")
            continue
        if jsonschema:
            try:
                jsonschema.validate(rec, schema)
            except Exception as e:  # noqa
                errors.append(f"{rec['slug']}: {e}")
                continue
        out = target / f"{rec['slug']}.json"
        text = json.dumps(rec, indent=2) + "\n"
        old = out.read_text() if out.exists() else None
        if old != text:
            changed.append(out)
            if a.write:
                out.parent.mkdir(parents=True, exist_ok=True)
                out.write_text(text)
    # sources table is optional (it exists in build_sqlite output)
    try:
        srcrows = db.execute("SELECT name,url,reported_role,status,origin,license,checked_at,last_http_status FROM sources ORDER BY name").fetchall()
    except sqlite3.OperationalError:
        srcrows = []
    if srcrows:
        src_path = ROOT / "data/sources.json"
        existing_src = json.loads(src_path.read_text())
        by_name = {s["name"]: s for s in existing_src}
        src_changed = False
        for (name, url, role, status, origin, lic, checked, http) in srcrows:
            s = by_name.get(name)
            if s is None:
                s = {"name": name, "url": url, "reported_role": role, "status": status, "origin": origin,
                     "license": lic, "adapter": None, "checked_at": checked, "last_http_status": http}
                existing_src.append(s)
                src_changed = True
            else:
                for k, v in {"url": url, "reported_role": role, "status": status, "origin": origin,
                             "license": lic, "checked_at": checked, "last_http_status": http}.items():
                    if s.get(k) != v:
                        s[k] = v
                        src_changed = True
        if src_changed:
            changed.append(src_path)
            if a.write:
                src_path.write_text(json.dumps(existing_src, indent=2) + "\n")
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1
    for c in changed:
        print(("updated " if a.write else "would update ") + str(c.relative_to(ROOT)))
    if not changed:
        print("no sqlite changes to write back")
    elif not a.write:
        print(f"dry-run: {len(changed)} files would change (use --write)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
