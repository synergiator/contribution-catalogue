# Evidence slots

Each public repo record carries eight `slots`. They start `null` and are written
by claimability. Judgement fields (`band`, verdict, priority, notes) live in the
private `synergiator/contribution-scratchpad`. A populated slot is:

```json
{"value": "...", "observed_at": "YYYY-MM-DD", "evidence": "file path, URL or API field"}
```

The slot names are the eight signals of the claimability lightweight endpoint
(`docs/superpowers/specs/2026-12-24-claimability-lightweight-endpoint-design.md`
in the operator workspace).

| Slot | Observed value |
|---|---|
| `license` | SPDX id, or `NOASSERTION`/`none` with the LICENSE header read |
| `agent_guidance` | present/absent, with the path (`AGENTS.md` or equivalent) |
| `contributing` | present/absent, path |
| `has_issues` | boolean |
| `archived` | boolean |
| `outside_merges_90d` | `{merged, sampled, median_days, sample}` |
| `unassigned_bugs` | integer count |
| `activity` | `{pushed_at, latest_release_days}` |

A null slot is **unobserved**: not a pass and not a fail. The 50-criterion
full-screen score is not copied into this catalogue; the private scratchpad may
reference a report.

## Discovery fields

| Field | Written by |
|---|---|
| `slug`, `url` | scout / `update_repos.py` |
| `discovered_via` | scout / `update_repos.py` (source name) |
| `added_at` | scout / `update_repos.py` |
| `status` | scout / `update_repos.py` (`new`); health check may set `stale`, `archived`, `unavailable` |
| `status_checked_at` | health check |

A health check that finds a repository archived or gone updates only `status`
and `status_checked_at`; it leaves the last observed slot values and their
`observed_at` in place.
