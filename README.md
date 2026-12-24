# Contribution catalogue

A shared blackboard of repositories worth considering for upstream contributions, and of the sources that point to them. It is **data and two small maintenance scripts**, not a scoring tool.

- `data/repos/<owner>/<repo>.json` — one record per repository. Discovery fields are filled; the eight claimability slots are `null` until **claimability** observes them and writes them back.
- `data/sources.json` — the discovery leads (directories, mentorships, reference tools). `unverified` until a check confirms them.
- `schema/` — JSON Schema for both files.
- `scripts/` — `check_sources.py` verifies source leads; `update_repos.py` extracts repository URLs from sources into new null-slot records; `validate.py` checks the data against the schema and invariants.

## Boundary

| Who writes | What |
|---|---|
| catalogue scripts / scouts | `slug`, `url`, `discovered_via`, `added_at`, `status`, `status_checked_at` on repos; `status`, `checked_at`, `last_http_status` on sources |
| claimability | the eight `slots` on each record — with `value`, `observed_at`, `evidence` |

Nothing here scores, ranks or qualifies a repository. A null slot is unobserved, not a pass.

**This repo is the public catalogue only.** Judgement and tracker state — `band`, verdict, priority, relationship history, traps, exclusions, next actions — live in a private Synergiator overlay, which references records here by `slug`. `validate.py` rejects private keys in this repo.

## Commands

```sh
python3 scripts/validate.py
python3 scripts/build_sqlite.py          # throwaway local SQLite index from the JSON
python3 scripts/dump_sqlite.py --write   # write SQLite session edits back to JSON
git config core.hooksPath .githooks      # enable pre-commit write-back + validation
python3 scripts/check_sources.py            # needs gh, or KURL for non-GitHub URLs
python3 scripts/update_repos.py             # dry-run: prints what would be added
python3 -m unittest discover -s tests
```

## License

Apache-2.0; see [LICENSE](LICENSE).
