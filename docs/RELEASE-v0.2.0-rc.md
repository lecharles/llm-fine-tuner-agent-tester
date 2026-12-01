# LLM Tuner v0.2.0-rc — Release Notes (month close)

**Tag:** `v0.2.0-rc` on `main` · **Date:** 2026-12-01 (slice S74, planned 11-30) · **Closes:** the November month — v0.1.1 (see `docs/RELEASE-v0.1.1.md`) → v0.2.0-rc covers S46–S74 plus the self-drafted S75 insert.

The v0.2.0 goal (see the theme header in `docs/COMMIT-TRAIN-NOVEMBER.md`): **convert the Mac-verify debt into v0.2.0 confidence** — the Phase 6 hybrid bridge end-to-end (pair → train on the Mac → results back in the web shell), the deferred quality backlog (search, ratings, settings, dedupe/merge, serving), and operator hygiene (backup, TLS plan, restart runbook, CI budget) — without breaking a single existing API contract.

**Why `-rc` and not `v0.2.0`:** the MAC-VERIFY board (15 slices, `docs/MAC-VERIFY.md`) is still 15/15 ☐ — every Mac-dependent claim in this release is code-verified on the VPS and test-verified, but hardware-verified by nobody yet. GA promotes the tag the moment Carlos's board has the recipes ticked (or explicitly waived).

## What shipped since v0.1.1

| Area | Slices | Highlights |
|------|--------|-----------|
| Phase 6 bridge (headline) | S49, S50, S62, S70, S73 | Token-paste pairing (`llmtuner companion --pair --hub`, token never in argv/history, 0600 pair.json, one-shot 401 re-pair), end-to-end **train handoff from the web shell** ("Train on this Mac" → WS job frame → loss streams into the web job card, no dataset pre-sync — pairs ride the job and land locally as `bridge` source), kill-mid-job/revoke failure halves pinned, `llmtuner serve` with correct `ollama list` (name:tag) import confirmation, DEMO v3 **Script C** walks the whole path |
| Data platform | S56, S67, S68, S71 | dedupe + cross-dataset merge (dry-run-first, oldest-kept, no-leak ownership), SQLite **FTS5 full-text search** (porter stemming, BM25, injection-proof MATCH builder, visibility-gated in the SQL) + Datasets search UI + **⌘K command palette** (keyboard-first, ownership-routed hits), 10-pair **starter demo auto-seeded at signup** (idempotent, re-seed endpoint, never breaks account creation) |
| Trust & visibility | S53, S72 | library read-only dataset detail + owner profile line (library is never a side door), seeded **randomized visibility fuzz** over the full principal × endpoint matrix with the 404-no-leak invariant as its spine and a state-snapshot proof the fuzz mutates nothing |
| Account UX | S64, S65 | Settings page (display name, password rotation with per-user throttle, honest stateless-session view, one-click bridge revoke), nine contextual guide bubbles across Library/History/Settings |
| Compare depth | S58, S75 | persisted 👍/👎 ratings + session leaderboard (error rows excluded from every count), **per-column errors survive reload** (`chat_messages.status`, alembic rev `b7d3f2a8c5e1`) |
| Training UX | S51, S59 | loss-curve axis labels + per-point hover tooltips shared by Train/Mac-card/History, per-user run serialization (409 refusal naming the blocking run, queue position in status) |
| Ops & hygiene | S46, S47, S55, S66, S69 | nightly `sqlite3 .backup` cron with integrity-check + rotation + tested restore drill (`docs/BACKUP.md`), edge-TLS decision doc (Caddy) + self-signed/certbot lane scripts, `:8090` restart runbook **and the drift detector that earned its keep twice** (18-day-stale and 15-day-stale processes found + restarted), CI pytest timing budget + always-uploaded artifacts, request-latency logging + p50/p95 in `/api/status` |
| Security stack | S54, S70 | passlib retired for direct bcrypt (72-byte truncation + NUL semantics preserved, hash-compat proofed on the old stack, malformed hashes fail closed), installer sweep so fresh Macs get the same bcrypt truth as production |
| Docs & process | S48, S57, S63, S73 | MAC-VERIFY board built and rebuilt to 15 slices (every pending Mac recipe in one place), GITHUB-ISSUES index reconciled against all 46 issues, QUICKSTART v3 + DEMO v3 (bridge chapter, Script C), screenshots re-verified byte-identical after the restart |

## The month's two catches (why this is an -rc)

1. **The search router never shipped** — S67 mounted `/api/search` in `main.py`'s import list but not via `include_router`; the S67/S72 tests built their own apps and stayed green while the live UI 404'd. S73 caught it by *reading the running instance*, S74 fixed it and pinned it with `tests/test_month_close_s74.py` (asserts against the REAL app object + openapi schema; fails 3/4 without the fix). Lesson recorded in the retro: fixture-built apps hide mount bugs — always include one real-app test.
2. **S62's `serve --create` false negative** — real `ollama list` prints `name:tag`; the fakes printed bare names, so a successful create "confirmed" as missing on every real Mac. S70 fixed the parse and retired the stale passlib installer lines.

## Quality gates at tag time (2026-12-01)

- pytest **272 green** (was 121 at v0.1.1) — `backend/.venv-smoke/bin/python -m pytest tests -q`, 40.77 s on the lane VPS (inside the S66 120 s budget; slowest phase well under the 10 s per-phase knob)
- `tsc --noEmit` exit 0; `vite build` clean (357.02 kB js / 34.46 kB css gz 105.04 / 7.03 kB)
- alembic single linear head `e5a9c3d7b481` (S67 FTS5), applied on the live `:8090` DB
- `:8090` restarted at close per the S55 runbook; post-restart checklist verified (CSP, health, openapi version, S74 `/api/search` live with 401-unauthenticated = mounted+guarded)
- openapi surface: **48 paths**, no breaking changes for existing consumers
- MAC-VERIFY board: 15 recipes, 15 ☐ — the ONLY thing between -rc and GA

## Version surfaces

- `llmtuner --version` → `llmtuner 0.2.0` (source of truth: `cli/llmtuner/__init__.__version__`; `__main__` fallback bumped in lockstep)
- FastAPI/openapi `/docs` header: `0.2.0` (`backend/main.py`)
- `frontend/package.json`: `0.2.0`
- Git tag: `v0.2.0-rc`
- Lockstep is now *tested*: `tests/test_month_close_s74.py::test_version_surfaces_in_lockstep` fails CI if any surface drifts.

## Breaking changes

None for existing API consumers. New behaviors worth knowing:

- `POST /api/training-runs` returns **409** when the same user already has an active run (S59); `/api/training-runs/{id}` status carries `queue_position`.
- Dataset/library reads unchanged in contract; search (S67) and ratings (S58) are additive; `chat_messages` gains nullable `status`/`rating` (S75/S58 migrations are zero-downtime add-columns).
- `/api/search` 503 (not 500) on an un-migrated DB — run `alembic upgrade head`.
- Fresh Mac installs (S70 sweep) get bcrypt 5.x, no passlib — indistinguishable to users, hash-compatible with every existing row.

## Upgrade / promote-to-GA recipe

1. Carlos works `docs/MAC-VERIFY.md` top to bottom (board order in the run-order tail); tick + date each row.
2. Findings land in the ledger; product bugs → December rows; doc bugs → fixed on the spot.
3. Clean board → re-tag: `git tag v0.2.0 v0.2.0-rc^{commit}` (or on the fix commit that closes the last finding) + `docs/RELEASE-v0.2.0.md` with the verification table.

Full slice-by-slice detail: `docs/COMMIT-TRAIN-NOVEMBER.md`. November retro: `docs/RETRO-2026-11.md`. December plan: `docs/COMMIT-TRAIN-DECEMBER.md`.
