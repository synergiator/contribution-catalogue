#!/usr/bin/env python3
"""Build a throwaway SQLite index from the JSON files, for local querying.

The JSON files are the source of truth; the SQLite file is derived and never
committed. Usage: python3 scripts/build_sqlite.py [--out PATH]
"""
import argparse
import json
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SLOTS = ["license", "agent_guidance", "contributing", "has_issues", "archived",
         "outside_merges_90d", "unassigned_bugs", "activity"]


def build(out):
    db = sqlite3.connect(out)
    db.executescript("""
    DROP TABLE IF EXISTS repos;
    DROP TABLE IF EXISTS sources;
    DROP TABLE IF EXISTS slots;
    CREATE TABLE repos (slug TEXT PRIMARY KEY, url TEXT, discovered_via TEXT, added_at TEXT, status TEXT, status_checked_at TEXT);
    CREATE TABLE sources (name TEXT PRIMARY KEY, url TEXT, reported_role TEXT, status TEXT, origin TEXT, license TEXT, checked_at TEXT, last_http_status INTEGER);
    CREATE TABLE slots (slug TEXT, name TEXT, value TEXT, observed_at TEXT, evidence TEXT, PRIMARY KEY (slug, name));
    """)
    files = sorted((ROOT / "data/repos").glob("*/*.json"))
    for f in files:
        r = json.loads(f.read_text())
        db.execute("INSERT INTO repos VALUES (?,?,?,?,?,?)",
                   (r["slug"], r["url"], json.dumps(r["discovered_via"]), r["added_at"], r["status"], r.get("status_checked_at")))
        for k in SLOTS:
            v = r["slots"].get(k)
            if v is not None:
                db.execute("INSERT INTO slots VALUES (?,?,?,?,?)",
                           (r["slug"], k, json.dumps(v.get("value")), v.get("observed_at"), v.get("evidence")))
    sources = json.loads((ROOT / "data/sources.json").read_text())
    for s in sources:
        db.execute("INSERT OR REPLACE INTO sources VALUES (?,?,?,?,?,?,?,?)",
                   (s["name"], s["url"], s.get("reported_role"), s.get("status"), s.get("origin"),
                    s.get("license"), s.get("checked_at"), s.get("last_http_status")))
    db.commit()
    returns = db.execute("SELECT count(*) FROM repos").fetchone()[0]
    db.close()
    return returns


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--out", default=str(ROOT / "catalogue.sqlite"))
    a = p.parse_args()
    n = build(a.out)
    print(f"built {a.out}: {n} repos")
    return 0


if __name__ == "__main__":
    sys.exit(main())
