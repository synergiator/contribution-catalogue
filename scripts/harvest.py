#!/usr/bin/env python3
"""Harvest target repository slugs from discovery sources into null-slot records.

Sources are meta (directories, mentorships, contributor tools). This script reads
their CONTENT and extracts GitHub repository URLs. A source's own repository is
never a target: every GitHub repo URL of a source is added to the meta denylist.

Per-source adapters are selected by the `adapter` field in data/sources.json:
  awesome-for-beginners-json  data.json -> repositories[].link
  up-for-grabs-yaml           _data/projects/*.yml -> site / upforgrabs.link
  markdown-github-links       markdown files -> github.com/owner/repo links
  html-github-links           rendered HTML -> github.com/owner/repo links
  null                        not harvested (records/reference tools)

New records carry only discovery fields; all evidence slots stay null.
Existing records keep everything and only append the source to discovered_via.
Dry-run by default; --write applies. --source NAME limits to one source.
"""
import argparse
import io
import json
import re
import subprocess
import sys
import tarfile
import tempfile
from datetime import date
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent.parent
SLOTS = ["license", "agent_guidance", "contributing", "has_issues", "archived",
         "outside_merges_90d", "unassigned_bugs", "activity"]
REPO_LINK = re.compile(r"https?://(?:www\.)?github\.com/([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)")
REPO_LINK_RAW = re.compile(r"(?<![/\w.-])github\.com/([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)")
SKIP_OWNERS = {"apps", "marketplace", "topics", "orgs", "features", "sponsors", "about", "settings",
               "login", "signup", "enterprise", "pricing", "security", "explore", "collections",
               "trending", "events", "customer-stories"}
SKIP_SLUG_RE = re.compile(r"\.(?:git|md|json|yml|yaml|png|jpg|svg|txt)$", re.I)


def kurl(url, accept_json=False):
    cmd = ["kurl", "-sS", "-L", "--max-time", "60", url]
    p = subprocess.run(cmd, capture_output=True)
    if p.returncode != 0:
        raise RuntimeError(f"kurl failed for {url}: {p.stderr.decode()[:200]}")
    return p.stdout


def gh_contents(repo, path):
    p = subprocess.run(["gh", "api", f"repos/{repo}/contents/{path}"], capture_output=True, text=True)
    if p.returncode != 0:
        raise RuntimeError(f"gh api failed for {repo}/{path}: {p.stderr[:200]}")
    return json.loads(p.stdout)


def gh_raw(repo, path, ref):
    import base64
    d = gh_contents(repo, path)
    return base64.b64decode(d["content"]).decode("utf-8", "replace")


def normalize_slug(owner_repo):
    s = owner_repo.strip().rstrip("/")
    if "/" not in s:
        return None
    owner, name = s.split("/", 1)
    name = name.split("?")[0].split("#")[0]
    if not owner or not name or owner in SKIP_OWNERS:
        return None
    if name.endswith(".") or SKIP_SLUG_RE.search(name):
        return None
    if not re.match(r"^[A-Za-z0-9_.-]+$", owner) or not re.match(r"^[A-Za-z0-9_.-]+$", name):
        return None
    return f"{owner}/{name}"


def extract_slugs(text):
    out = []
    for m in list(REPO_LINK.finditer(text)) + list(REPO_LINK_RAW.finditer(text)):
        s = normalize_slug(m.group(1))
        if s:
            out.append(s)
    return out


def meta_denylist(sources):
    deny = set()
    for s in sources:
        u = urlparse(s["url"])
        if u.netloc.endswith("github.com"):
            parts = [x for x in u.path.split("/") if x]
            if len(parts) >= 2 and parts[0] not in SKIP_OWNERS:
                deny.add(f"{parts[0]}/{parts[1]}")
    return deny


def source_site_names(sources):
    """Repository names that are a source's own site repo (e.g. buger/helpwanted.dev)."""
    out = set()
    for s in sources:
        host = urlparse(s["url"]).netloc.lower()
        host = host.split(":")[0]
        if host.startswith("www."):
            host = host[4:]
        if host and "." in host:
            out.add(host)
    return out


def is_meta_like(slug):
    """Curated-list repos are meta, not software targets."""
    name = slug.split("/", 1)[1].lower()
    return name.startswith("awesome-") or name.endswith("-awesome") or name.endswith("-awesome-list")


# --- adapters: each returns (list[slug], note) -------------------------------

def adapter_awesome_for_beginners(sources, src):
    data = json.loads(kurl("https://raw.githubusercontent.com/MunGell/awesome-for-beginners/main/data.json"))
    slugs = []
    for r in data.get("repositories", []):
        link = r.get("link", "")
        u = urlparse(link)
        if u.netloc.endswith("github.com"):
            parts = [x for x in u.path.split("/") if x]
            if len(parts) >= 2:
                slugs.append(f"{parts[0]}/{parts[1]}")
    return slugs, f"data.json repositories ({len(data.get('repositories', []))} entries)"


def adapter_up_for_grabs(sources, src):
    # one tarball fetch; gh-pages branch holds _data/projects/*.yml
    repo = "up-for-grabs/up-for-grabs.net"
    blob = kurl(f"https://codeload.github.com/{repo}/tar.gz/refs/heads/gh-pages")
    slugs, n = [], 0
    with tarfile.open(fileobj=io.BytesIO(blob), mode="r:gz") as tf:
        for m in tf.getmembers():
            if "_data/projects/" in m.name and m.name.endswith((".yml", ".yaml")):
                n += 1
                txt = tf.extractfile(m).read().decode("utf-8", "replace")
                # site: https://github.com/owner/repo ; fallback upforgrabs.link
                for line_key in ("site:", "link:"):
                    for line in txt.splitlines():
                        if line.strip().startswith(line_key):
                            u = urlparse(line.split(":", 1)[1].strip().strip("'\""))
                            if u.netloc.endswith("github.com"):
                                parts = [x for x in u.path.split("/") if x]
                                if len(parts) >= 2 and parts[0] not in ("labels",):
                                    slugs.append(f"{parts[0]}/{parts[1]}")
                            break
    return slugs, f"_data/projects ({n} yml files)"


def adapter_markdown_github_links(sources, src):
    slugs, files = [], []
    if "agentic-first-contributions" in src["url"]:
        repo = "onchainengineer/agentic-first-contributions"
        items = gh_contents(repo, "projects")
        for it in items:
            if it["name"].endswith(".md"):
                txt = gh_raw(repo, f"projects/{it['name']}", "main")
                files.append(it["name"])
                slugs += extract_slugs(txt)
    elif "cncf/mentoring" in src["url"]:
        for prog in ("lfx-mentorship", "outreachy", "summerofcode"):
            try:
                items = gh_contents("cncf/mentoring", f"programs/{prog}")
            except RuntimeError:
                continue
            for it in items:
                if it["name"].endswith(".md"):
                    txt = gh_raw("cncf/mentoring", f"programs/{prog}/{it['name']}", "main")
                    files.append(f"{prog}/{it['name']}")
                    slugs += extract_slugs(txt)
    else:
        raise RuntimeError(f"no markdown adapter for {src['url']}")
    return slugs, f"markdown files ({len(files)})"


def adapter_html_github_links(sources, src):
    html = kurl(src["url"]).decode("utf-8", "replace")
    return extract_slugs(html), "rendered html"


ADAPTERS = {
    "awesome-for-beginners-json": adapter_awesome_for_beginners,
    "up-for-grabs-yaml": adapter_up_for_grabs,
    "markdown-github-links": adapter_markdown_github_links,
    "html-github-links": adapter_html_github_links,
}


def load_repos():
    out = {}
    for p in sorted((ROOT / "data/repos").glob("*/*.json")):
        r = json.loads(p.read_text())
        out[r["slug"]] = r
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true", help="apply changes to data/")
    ap.add_argument("--source", help="limit to one source name")
    a = ap.parse_args(argv)
    sources = json.loads((ROOT / "data/sources.json").read_text())
    repos = load_repos()
    deny = meta_denylist(sources)
    site_names = source_site_names(sources)
    today = date.today().isoformat()
    summary = []
    touched = False
    for s in sources:
        if a.source and s["name"] != a.source:
            continue
        adapter = s.get("adapter")
        if not adapter or adapter not in ADAPTERS:
            summary.append((s["name"], adapter or "-", 0, 0, 0, 0, "skipped (no adapter)"))
            continue
        try:
            slugs, note = ADAPTERS[adapter](sources, s)
        except Exception as e:  # noqa
            summary.append((s["name"], adapter, 0, 0, 0, 0, f"ERROR {e}"))
            continue
        seen = set()
        new, added_via, already, denied = [], [], 0, 0
        for sl in slugs:
            if sl in seen:
                continue
            seen.add(sl)
            if (sl in deny or sl.startswith("synergiator/")
                    or sl.split("/", 1)[1].lower() in site_names or is_meta_like(sl)):
                denied += 1
                continue
            if sl in repos:
                if s["name"] not in repos[sl]["discovered_via"]:
                    added_via.append(sl)
                    if a.write:
                        repos[sl]["discovered_via"].append(s["name"])
                already += 1
                continue
            new.append(sl)
        if a.write:
            for sl in new:
                repos[sl] = {
                    "slug": sl,
                    "url": f"https://github.com/{sl}",
                    "discovered_via": [s["name"]],
                    "added_at": today,
                    "status": "new",
                    "status_checked_at": None,
                    "slots": {k: None for k in SLOTS},
                }
            if added_via:
                for sl in added_via:
                    out = ROOT / "data/repos" / f"{sl}.json"
                    out.parent.mkdir(parents=True, exist_ok=True)
                    out.write_text(json.dumps(repos[sl], indent=2) + "\n")
            for sl in new:
                out = ROOT / "data/repos" / f"{sl}.json"
                out.parent.mkdir(parents=True, exist_ok=True)
                out.write_text(json.dumps(repos[sl], indent=2) + "\n")
            s["checked_at"] = today
            s["last_http_status"] = 200 if not note.startswith("ERROR") else None
            touched = True
        summary.append((s["name"], adapter, len(seen), len(new), already + len(added_via), denied, note))
    w = max(len(x[0]) for x in summary) if summary else 0
    print(f"{'source'.ljust(w)}  {'adapter':26} {'uniq':>5} {'new':>5} {'known':>5} {'meta':>4} note")
    for name, adapter, uniq, new, known, denied, note in summary:
        print(f"{name.ljust(w)}  {str(adapter):26} {uniq:5} {new:5} {known:5} {denied:4} {note}")
    if a.write and touched:
        (ROOT / "data/sources.json").write_text(json.dumps(sources, indent=2) + "\n")
        print("wrote data/repos/ and data/sources.json")
    elif not a.write:
        print("dry-run (use --write)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
