# Commit Train — December 2026 (DRAFT — awaiting Carlos's GO)

Status: **drafted 2026-12-01 by the S74 month close.** Nothing here is armed:
per the November pattern, the rows flip `DRAFT → TODO` only when Carlos gives
the GO (issue #19 umbrella stays open until then). Scheduling is unchanged:
the lane burns TODO rows oldest-first whose DATE is the previous calendar day
(UTC) or earlier, catch-up cap 3 rows per run, and when the calendar is
exhausted the lane self-drafts the next sensible slice from `docs/ROADMAP.md`
+ `docs/MAC-VERIFY.md` debt so the day never zero-pushes.

Theme for the month: **v0.2.0-rc → v0.2.0 GA — burn the Mac-verify board,
close the loops the November retro named.** The `v0.2.0-rc` tag
(`docs/RELEASE-v0.2.0-rc.md`) is the baseline; every row either makes the
board tickable, closes a retro "carried into December" item, or ships real
depth while the board waits.

|| S# | DATE | Slice | Scope | MAC | STATUS |
|----|------|-------|-------|-----|--------|
| S76 | 12-02 (Wed) | Generalize the S74 lesson: real-app mount census in CI — pin the router count + every prefix against `main.app`/openapi in a dedicated fast test, and make `.github/ci.yml` fail if `import main` ever half-boots | backend/, tests/, .github/ | - | DRAFT |
| S77 | 12-03 (Thu) | Mac session support kit: single-command verify script per board row 1→3 (`mac_verify.sh --row 1..3`) so Carlos ticks with one paste each; findings format + intake instructions at the top of MAC-VERIFY.md | scripts/, docs/ | • | DRAFT |
| S78 | 12-04 (Fri) | Mac-verify checkpoint #4 — lane consumes board rows 1→3 + 11 findings (icon/bundle/menubar/app-window): fix what's broken (cli/, install/), re-shoot guidance, tick dates written back | cli/, install/, docs/ | • | DRAFT |
| S79 | 12-05 (Sat) | Bridge hardening from Script C (VPS-safe half): companion reconnect backoff+jitter pin, heartbeat staleness badge threshold in the web UI, pair.json corruption → actionable error not traceback | frontend/, companion/ | - | DRAFT |
| S80 | 12-06 (Sun) | Backup/ops depth: `backup_db.sh` restore-drill as a scripted `--verify-restore` mode + `/api/status` carries last-backup age from the backup dir (read-only stat, no new table) | scripts/, backend/ | - | DRAFT |
| S81 | 12-08 (Tue) | Mac-verify checkpoint #5 — lane consumes board rows 4–8 + 12–14 findings (installer/companion/bridge/artifacts/serve); the December TLS + GA decision depends on these | cli/, install/, backend/ | • | DRAFT |
| S82 | 12-09 (Wed) | Issue bookkeeping sprint (token-refresh dependent, docs-only fallback otherwise): execute the 23 RESOLVED-flip-pending `gh issue close` commands from GITHUB-ISSUES.md, reconcile #25 ADR sign-off status, update the index tally | docs/ | - | DRAFT |
| S83 | 12-10 (Thu) | Search 3: search the Compare transcripts + History (reuse `core/fts.py` DDL — third index pair or query-side union, lane decides from code), wire into the ⌘K palette groups | backend/, frontend/ | - | DRAFT |
| S84 | 12-11 (Fri) | Library 3: model detail read page + owner profile line for shared MODELS (S53 shape applied symmetrically; fuzz S72 oracle extends to cover it) | backend/, frontend/, tests/ | - | DRAFT |
| S85 | 12-12 (Sat) | Edge TLS phase 0→1: Caddy on the loopback-rebind config from EDGE-TLS.md, executed against :8090 via the lane scripts (operator window or chown permitting; docs-only fallback records the exact commands + blockers) | deploy/, scripts/, docs/ | - | DRAFT |
| S86 | 12-15 (Tue) | Mac-verify checkpoint #6 — board rows 9–10 + 15 findings (spikes + docs walkthrough #15); DEMO v3 corrections from the walkthrough ride this row | docs/, frontend/ (doc-verified fixes only) | • | DRAFT |
| S87 | 12-16 (Wed) | Screenshot re-shoot intake: authenticated subjects (pairing sheet, Mac-job card, Settings, ⌘K) from the Mac session get committed to `docs/screenshots/`, SCREENSHOTS.md inventory flips, README "deployed app" link row updates for v0.2 (needs Carlos's PNG drop; placeholder-lane half = inventory + README prep) | docs/, README.md | • | DRAFT |
| S88 | 12-17 (Thu) | Perf follow-through: p50/p95 window (S69) gets an alert threshold in keepalive health-check output + the `/api/status` latency block rendered in Settings (ops visibility loop closed) | backend/, frontend/, scripts/ | - | DRAFT |
| S89 | 12-18 (Fri) | Train queue phase 2 (S59 follow-up): queued (not refused) second run per user — bounded queue depth 3, position payload already exists, cancel endpoint, UI affordance on the run card | backend/, frontend/ | - | DRAFT |
| S90 | 12-19 (Sat) | December weekend polish: a11y sweep of everything shipped since the S19 pass (palette, ratings, settings, search UI) — focus order, aria-pressed live regions, reduced-motion on `.cmdk-*` | frontend/ | - | DRAFT |
| S91 | 12-22 (Tue) | Mac-verify checkpoint #7 (buffer row): anything still untickable on the board by mid-December gets either fixed here or explicitly WAIVED in writing (waivers are the gate input for GA) | per findings | • | DRAFT |
| S92 | 12-23 (Wed) | v0.2.0 GA gate: board 15/15 ticked-or-waived → cut `v0.2.0` tag + `docs/RELEASE-v0.2.0.md` (verification table: who verified what when); otherwise rc+1 triage row listing the blocking findings and their fix plans | repo, docs/ | • | DRAFT |
| — | 12-24 … 12-27 | **Holiday window** — no planned rows; nightly lane runs use rule 3 (self-draft from ROADMAP/MAC-VERIFY debt, VPS-safe scopes only, one commit minimum per day holds) | — | - | — |
| S93 | 12-29 (Tue) | ROADMAP checkbox hygiene + state sync: Phase 5 boxes (all shipped — flip with S## citations), Phase 6 partials, GITHUB-ISSUES re-reconcile, January themes seeded from what slipped | docs/ | - | DRAFT |
| S94 | 12-30 (Wed) | v0.2.0 post-GA polish pickup: the three best UX findings from the December Mac session + Script C rerun against the GA build (DEMO doc bump to v3.1 if anything moved) | frontend/, docs/ | • | DRAFT |
| S95 | 12-31 (Thu) | Year close: v0.2.x patch cut if anything landed post-GA, 2026 annual metrics roll-up (tests 46→N, slices, streak math), `docs/RETRO-2026.md` draft skeleton for January | repo, docs/ | - | DRAFT |
| S96 | 12-02 (Wed) | Error explainer 2: LLM escalation of rule-miss failures — explicit "Ask AI" on the failed-run card, redacted + tail-clipped log to the generation ladder, rules-first merged answer — SELF-DRAFTED per rule 3 (December rows are all DRAFT pending GO; the day must not zero-push) | backend/, frontend/, tests/, docs/ | - | DONE 2026-12-02 (lane run) — `backend/training/explainer_llm.py`: the LLM half of the ROADMAP "Training error explainer" section, layered on S29's rule map (rules stay deterministic + free + offline; the model NEVER replaces a matched rule, only augments/overwrites the "Unclassified failure" fallback). Safety before spend: every error blob is SECRET-REDACTED (`sk-…`/`sk-ant-…`/`hf_…`/`ghp_…`/`…key: value` shapes → `[REDACTED]`, over-redaction accepted) and tail-CLIPPED to 6000 chars with an explicit marker before `api_agents.call_json_tool` is dialed (tracebacks end at the real exception; the runner persists tail-shaped text anyway per #42). Structured reply via forced tool `emit_error_explanation` {entries:[title,cause,fix]}, sanitized to ≤4 string entries of ≤500 chars each — junk (nulls, ints, 2 KB titles, non-dicts) is cleaned or dropped, never rendered, never a 500. Per-(run, error-text-hash) in-memory cache, bounded 64 FIFO: the error of a finished run is immutable, so re-clicks never re-bill; restart clears it (same life as S69's window). Router: NEW `POST /api/training-runs/{id}/explain-llm` — owner-scoped 404-no-leak ("Training run not found", byte-identical vs ghost id), 400 when the run recorded no error text (model never dialed), response `ExplainLlmOut {entries:[{title,cause,fix,source:"rule"|"llm"}], llm_used, cached, error}`: rules first deduped by title, AI entries after, generic fallback dropped ONLY when the model actually answered; provider failure = 200 + `llm_used:false` + actionable error line (the degraded shape — this endpoint can never fail because a model did). GET /{id}/explain untouched byte-for-byte (a pure read stays free — pinned). Frontend `Train.tsx`: "Ask AI about this failure" button under the explainer cards (the ONE explicit user action in the app that spends a hosted call), busy-guarded "Thinking…", provenance chips: `.ai-badge` on llm entries, "cached answer (no new API call)" note, S30-shape hint bubble stating exactly what leaves the server (redacted log tail, nothing else). state resets per run so an AI answer never rides onto a different run; a failed fetch keeps the rules visible. `types.ts`: `ExplainedEntry`/`ExplainLlmResult` (api.ts untouched — apiFetch's POST is enough). theme.css: `.ai-badge`/`.explain-ai-row` (marks WHO said it, not how the run went). Tests `tests/test_explain_llm_s96.py`: 10 (generic→AI merge, rule-dedup-first, honest degrade, junk sanitize, redact+clip+bound proof on the captured prompt, cache no-rebill, 400 no-error, 404-no-leak both ways, GET contract unchanged, real-`main.app` openapi mount pin per the S74 rule). **Suite 282 passed in 37.4 s** (was 272), tsc exit 0, vite build clean (1812 modules, 358.36 kB js / 34.76 kB css). ROADMAP: the "Training error explainer" section records its now-complete shape. No migration, no new deps, api_agents boundary untouched (backend→api_agents is the sanctioned direction, ADR-002). Done — no Mac recipes (board-unattached; the feature is server+web, verifiable on the VPS alone). |

## Explicitly deferred / not scheduled (this month is for GA, not growth)

- Password-reset-by-email (needs an SMTP decision + secrets), per ADR-001 stays out.
- The two spike platforms (React Native / native macOS, board 9–10) — recipes exist, no lane work until someone picks a direction (issue #25 chain).
- Advanced training mode / hyperparameter surface (ROADMAP parking lot).

## Standing lane rules (unchanged from November)

1. One visible commit minimum per run; zero-push = run failure.
2. Oldest-first TODO burns; catch-up cap 3 rows/run; today's row reserved for hotfixes.
3. Exhausted calendar → self-draft from ROADMAP + MAC-VERIFY debt (rule 3 keeps the streak, never scope-creeps).
4. Verify before commit: `backend/.venv-smoke/bin/python -m pytest tests -q` all green; frontend gate `tsc --noEmit` + `npm run build` whenever `frontend/` is touched.
5. Every new router gets at least one assertion against the REAL `main.app` (S74 lesson — fixture-mounted tests hide mount bugs).
