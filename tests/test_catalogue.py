import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SLOTS = {"license", "agent_guidance", "contributing", "has_issues", "archived",
         "outside_merges_90d", "unassigned_bugs", "activity"}


class CatalogueTest(unittest.TestCase):
    def test_validate_passes(self):
        p = subprocess.run([sys.executable, "scripts/validate.py"], cwd=ROOT,
                           capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("OK:", p.stdout)

    def test_records_have_null_slots(self):
        repos = [json.loads(p.read_text()) for p in sorted((ROOT / "data/repos").glob("*/*.json"))]
        self.assertGreater(len(repos), 0)
        for r in repos:
            self.assertEqual(set(r["slots"]), SLOTS)
            self.assertTrue(all(v is None for v in r["slots"].values()))

    def test_sources_are_never_silently_verified(self):
        sources = json.loads((ROOT / "data/sources.json").read_text())
        for s in sources:
            if s["status"] == "unverified":
                self.assertIsNone(s.get("license"))


if __name__ == "__main__":
    unittest.main()


class SqliteRoundtripTest(unittest.TestCase):
    def test_roundtrip_is_lossless(self):
        import tempfile, os
        db = os.path.join(tempfile.mkdtemp(), "c.sqlite")
        subprocess.run([sys.executable, "scripts/build_sqlite.py", "--out", db], cwd=ROOT, check=True, capture_output=True)
        p = subprocess.run([sys.executable, "scripts/dump_sqlite.py", "--db", db], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("no sqlite changes to write back", p.stdout)
