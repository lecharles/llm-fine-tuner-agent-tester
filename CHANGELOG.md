# Changelog

All notable changes to **LLM Tuner** — the fine-tune, test, and serve loop for
small models on your own Apple Silicon Mac, with an optional hosted web shell.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and
the project adheres to [Semantic Versioning](https://semver.org/). Development
happens in slices (`S##`) burned on the commit train — the full record lives in
[`docs/COMMIT-TRAIN.md`](docs/COMMIT-TRAIN.md) (Sept–Oct),
[`docs/COMMIT-TRAIN-NOVEMBER.md`](docs/COMMIT-TRAIN-NOVEMBER.md),
[`docs/COMMIT-TRAIN-DECEMBER.md`](docs/COMMIT-TRAIN-DECEMBER.md), and
(from 2027) [`docs/COMMIT-TRAIN-JANUARY.md`](docs/COMMIT-TRAIN-JANUARY.md).
Release notes
carry the deep story:
[v0.1.0](docs/RELEASE-v0.1.0.md) ·
[v0.1.1](docs/RELEASE-v0.1.1.md) ·
[v0.2.0-rc](docs/RELEASE-v0.2.0-rc.md).

## [Unreleased] — on the road to v0.2.0 GA (since 2026-12-01)

Thirty-two slices shipped after the `v0.2.0-rc` tag (S96–S126 plus S135,
self-drafted while the December and January calendars await GO). The suite grew
272 → 382 tests and held at 382 through the whole S119–S126 + S135
docs-and-ops arc (no code tests needed adding — that was the point of those
slices; re-verified 2027-01-02); `tsc --noEmit` and `vite build` stayed clean
at every frontend-touching commit.

### Added

- **"Ask AI" failure escalation** — rule-miss training failures can be explained
  by the generation ladder: explicit click, secret-redacted + tail-clipped log,
  rules-first merged answer, honest degradation when no provider answers,
  per-run cached so re-clicks never re-bill (S96).
- **Auto-drafted use-case prompt** — opening a dataset with no saved prompt
  pre-fills the generation editor from its name/description; nothing is written
  until *Save prompt*, and typing beats the draft (S97).
- **Resumable compares** — `GET /api/chat-sessions` lists recent sessions with
  their stored model picks + message counts; a chip strip in Compare reloads the
  transcript, leaderboard, and pickers of any past session (S98).
- **Context-window management** — each column replays only its newest 8 turns
  under a 12 000-char budget (oldest evicted first, newest never dropped); the
  turn response reports what was trimmed and the UI says so in plain words (S99).
- **Branded API reference** — `/docs` and `/redoc` render in the app theme
  (Swagger dark+light overlays, ReDoc theme, filter box, `persistAuthorization`
  so the JWT survives reloads) (S100).
- **OS-aware theming** — the theme cycle is now system→light→dark; the saved
  choice paints the auth screens before login, follows `prefers-color-scheme`
  live, and carries into the branded docs pages (S101).
- **In-app guides** — `/guides`: a nine-section handbook (the loop, fine-tuning
  in plain words, dataset design, the iters ladder + loss-curve reading, testing,
  export/serving, the Mac bridge, sharing, keyboard) with sticky TOC, deep
  links, and sidebar/⌘K/Welcome entry points (S102).
- **Model families beyond Llama** — a 7-row trainable catalog (Llama 3.2 1B/3B,
  Qwen2.5 0.5B/1.5B/3B, Gemma 3 1B/4B — every repo existence-smoked against
  HuggingFace), served at `GET /api/training-runs/models`, enforced at run start,
  generating the fuse map (one source of truth), with a base-model picker on
  Train (S103).
- **Account data ownership** — `GET /api/auth/export` ships the entire hosted
  story as one JSON download (never password or token hashes);
  `DELETE /api/auth/account` (password-confirmed) makes the hosted side forget
  everything while the Mac keeps its bytes (S104), wired into a Settings →
  *Your data* card with honest post-erase sign-out (S105).
- **Serve in the web** — Models cards gained a *Serve* panel: live Modelfile
  render (S62 endpoint), import-time quantize picker, copyable `ollama create`
  line, and the honest no-GGUF conversion recipe (S106).
- **Prune the shelf** — `DELETE` endpoints for training runs, model records, and
  compare sessions behind the S56 dry-run preview: one shared cascade, honest
  counts, and the run workspace folder removed on the machine that trained (S107).
- **The queue, visible** — S59's `queue_position` renders as an "in line · #N"
  chip on queued run cards, and a second start now surfaces the 409 as a calm
  amber note with a jump to the blocking run (S109).
- **The bridge, with memory** — the companion reports its run-workspace artifact
  pointers on connect and after every train/fuse job (sha256 only for ≤8 MiB
  files — a multi-GB model is never opened); the Bridge page reads S50's job
  history (live loss replay) and S26's pointer ledger (*What lives on your Mac*,
  forget-with-confirm) (S110).
- **Explainers in History** — the S29/S96 failure explainer became a shared
  component; past failed runs explain themselves on the History detail card,
  Ask AI included (S112).
- **Bridge doors 2+3** — the last dead grant scopes finally dispatch from the
  web: *Fuse on this Mac* (completed train cards + the durable adapter-ledger
  row) and *Pull into Ollama* (serve-scoped device cards); hub-side model-tag
  validation rejects bad frames before they are ever built (S113).
- **Fuse, with paper trail** — every dispatched fuse attempt appends a bounded
  `fuse-attempts.log` block in the Mac run workspace (outcome · timestamp · rc ·
  clipped streams, one-generation rotation); failed fuse jobs now carry the real
  `mlx` reason from `fuse.log` and show it in the web card — the evidence half
  of issue #46 (S115).
- **A canonical changelog** — this file: the whole v0.1 → v0.2 story in one
  user-readable history (Keep a Changelog 1.1.0 + SemVer, newest-first, every
  entry citing its S## so the ledgers stay the ground truth it summarizes),
  built from a `git tag`-range audit that proved no other change record existed
  (S119; its own catch-up rides S125).

### Changed

- `docs/MAC-VERIFY.md` synced to the shipped truth: board now **21 rows** —
  S103/S107 (S108), S110 (S111), S113 (S114), S115 (S116) joined with full
  recipes; run-order and GA-gate cross-refs repaired at each step.
- `docs/BRIDGE.md` rewritten end to end to describe the bridge that actually
  shipped — pairing, the four handoff doors, bridge memory, the fuse paper
  trail, and only-honest limits (S117).
- `README.md` rewritten for v0.2: the front window finally matches the house —
  bridge, catalog, search/⌘K, guides, export/erase, prune, ops story (S118).
- `docs/ERD.md` + `docs/ARCHITECTURE.md` rebuilt to describe the app that
  exists: all 9 tables with their real columns and the 12-revision alembic
  timeline, the Phase 6 pair (`bridge_permissions` / `device_artifacts`), the
  FTS5 search mirror, and the September "PostgreSQL" claim retired to the
  SQLite truth the app actually ships (S120).
- `docs/ROADMAP.md` state sync — the plan the GA narrative gets written FROM:
  Phase 5 now 7/8 and Phase 6 4/6 with every flip citing its S##, the falsified
  "[x] PostgreSQL wired" line corrected, and the September demo-prep list
  marked historical (S121).
- `docs/USER_STORIES.md` reconciled — five September-stale flips (#15 GGUF
  export, #16 model delete, #19 past sessions, #22 model families, #23 in-app
  guides; Done column 18 ✓ → 23 ✓, #24 deliberately still open) — and the
  nightly-backup label truth-synced across `BACKUP.md` / `PUBLIC-INSTANCE.md`
  / `ARCHITECTURE.md`: this box is `America/Los_Angeles`, so `0 4 * * *`
  fires **04:00 PT = 12:00 UTC**, decoded straight from the scheduled
  snapshots' own UTC-stamped filenames; schedule kept on purpose (S124).
- The record keeps its own ledger: `CHANGELOG.md` synced to year-end (S125 —
  the slice census caught up to S124 and the takeover count corrected from
  two to five), and the train opened its 2027 calendar (S126 —
  `docs/COMMIT-TRAIN-JANUARY.md`, DRAFT rows awaiting GO with the December
  backlog carried in, plus the 2026 annual roll-up: 253 commits since the
  Jun 29 first push, 105 slices burned, 46 → 382 tests, three consecutive
  scheduled backups and a green drift-detector check on New Year's morning).
- `docs/GITHUB-ISSUES.md` re-reconciled for the first time since S57 (S135):
  #38 RESOLVED (/guides shipped at S102), #33 now cites both explainer phases
  (S96 Ask AI + S112 in History), #37's "Swagger theming not started" retired
  (S100/S101), #16 moved to honest PARTIAL so the Mac-screenshot half is never
  pre-claimed, the test census caught up (176 → 382), and upstream state
  live-verified 2027-01-02 — still exactly four issues closed, so the
  flip-pending bookkeeping (now 23 issues, re-cut +38 −16) is reissued for
  Carlos rather than silently grown.

### Fixed

- Five interrupted train runs (12-10, 12-13, 12-16, 12-19, 12-28) were taken
  over — found uncommitted in the working tree, finished, verified, and closed
  before commit: S104, S107 (missing `ConfirmDialog` render + prune CSS), S110
  (zero test coverage → 14 new artifact-scan tests), S113, and S122 — each
  noted "taken over" in the ledger (the earlier "two" census in this file
  predated the S113/S122 takeovers and missed S104; corrected by S125).
- The `scripts/keepalive.sh check` false-alarm class: its single 6 s probe
  false-logged `STILL DOWN` on slow boots (12-07, 12-11) and, on 12-28, exited
  0 while the box sat DOWN — the probe had answered 200 from the dying
  predecessor. The UP decision now requires two `/health` probes 1 s apart and
  the restart path polls 15 × 2 s, re-launching whenever no pid matches, so a
  boot that loses the port bind-race retries inside the same cron tick (S122).
- The same run closed an 8-day deploy gap the drift detector caught: `:8090`
  had been serving a stale Dec 11 build since S113 merged — the board's own
  fuse/serve preconditions were 404-not-404 on the live box — restarted per the
  S55 runbook, openapi re-proven at 54 paths / 0.2.0 with the doors present
  (S122).
- The nightly backup that never ran: `docs/BACKUP.md` claimed "Cron
  (installed)" for 53 days while the crontab held zero backup entries — the
  doc's own line installed verbatim, and the only snapshot on disk sat three
  alembic revisions behind live (a restore-as-written would have been a
  schema-downgrade trap). Restore drill re-run with receipts (integrity ok,
  alembic == live head, every table count + full-row sha256 match); scheduled
  snapshots have landed nightly since 12-30, `backup.log` printing one
  `backup_db: ok` line a day (S123, proven on the wire S124).

## [0.2.0-rc] — 2026-12-01

The November arc: **convert Mac-verify debt into v0.2.0 confidence** (S46–S75,
121 → 272 tests). Tagged `-rc` because the Mac-verify board (then 16 rows) is
the GA gate — code shipped and tested, hardware verification pending.

### Added

- **The companion bridge, end to end** — paste-pairing
  (`llmtuner companion --pair --hub`; token never in argv/history, one-shot 401,
  0600 `pair.json`), **Train on this Mac** over the WS hub with loss streaming
  into a web job card, and `llmtuner serve` generating importable Ollama
  Modelfiles (S49, S50, S62, S70).
- **Data platform depth** — dataset dedupe + cross-dataset merge (dry-run first,
  oldest kept, no-leak ownership); SQLite FTS5 full-text search (porter stemming,
  BM25, visibility enforced in the SQL) with a Datasets search UI and a
  keyboard-first ⌘K command palette; a 10-pair starter demo auto-seeded at
  signup (S56, S67, S68, S71).
- **Trust & visibility** — read-only library dataset detail + owner profile line
  (the library is never a side door); a seeded randomized visibility fuzz over
  the full principal × endpoint matrix with the 404-no-leak invariant as its
  spine (S53, S72).
- **Account UX** — Settings page (display name, password rotation, honest
  session view, bridge grant list + one-click revoke) and nine contextual guide
  bubbles (S64, S65).
- **Compare depth** — persisted 👍/👎 ratings with a session leaderboard, and
  per-column errors that survive reload (`chat_messages.status`; S58, S75).
- **Training UX** — loss-curve axis labels + per-point hover tooltips shared by
  Train/Mac-card/History; per-user run serialization (409 refusal + queue
  position in the status payload) (S51, S59).
- **Ops** — nightly `sqlite3 .backup` cron with integrity checks, rotation, and
  a tested restore drill; edge-TLS decision doc (Caddy) + self-signed/certbot
  scripts; the `:8090` restart runbook with a drift detector that earned its
  keep twice; request-latency logging + p50/p95 in `/api/status` (S46, S47,
  S55, S69).
- **CI** — pytest timing-budget gates + always-uploaded artifacts (S66);
  companion protocol unit tests against a fake hub, no sockets (S52).

### Changed

- **passlib retired** for direct `bcrypt` (unpinned 5.x): hash-compat proofed on
  the old stack, 72-byte truncation + NUL semantics preserved, malformed stored
  hashes now fail closed; installers and CI aligned to the same truth (S54, S70).
- Docs board: `MAC-VERIFY.md` built (S48) and rebuilt to 15 slices (S63);
  `GITHUB-ISSUES.md` reconciled against all 46 issues (S57); QUICKSTART/DEMO v3
  with the bridge chapter and Script C (S73).

### Fixed

- The `/api/search` router mount bug — mounted-but-404 on the live app while
  fixture-mounted tests stayed green — pinned by assertions against the REAL
  `main.app` (S74).
- `llmtuner serve --create` false negative against real `ollama list`
  (`name:tag` rows; the VPS fakes used bare names and hid it) (S70).

## [0.1.1] — 2026-11-01

October arc: make the shipped loop *pleasant and safe* (S17–S45 + H3/H4,
46 → 121 tests) without breaking a single API contract.

### Added

- **Look & feel** — the `theme.css` design system applied over the app,
  ConfirmDialog + VU-meter loader, WCAG AA contrast + keyboard/focus/skip-link
  a11y pass, shared EmptyState, Linear-style user menu (S17–S20, S39).
- **The public instance** — the web shell deployed on the VPS `:8090` with a
  runbook, then a perf/security sweep: 9 list-query indexes, CSP + baseline
  headers, login throttling, OSV dependency audit (S21, S44).
- **Phase 6 direction** — ADR-001 recommends the hybrid path (web shell + local
  companion); React Native + native-macOS spike docs with numbered Mac recipes
  (S22, S42, S43).
- **The local runtime path** — `install/macos.sh` one-command installer +
  double-click `.command`, the WS companion skeleton, the opt-in bridge with
  scoped/revocable permissions, and the device-artifact pointer ledger — the
  split where model bytes never leave the Mac (S23–S26).
- **Datasets & training UX** — zero-LLM use-case prompt suggester, LoRA
  rank/alpha/lr with validated UI, deterministic training-error explainer cards,
  in-app hint bubbles (S27, S29, S30, S33).
- **Sharing** — private/public visibility on datasets + models (owner-or-public
  reads, no existence leak) and the `/library` public page (S31, S32).
- **History & compare** — the `/history` page with loss replay + log viewer;
  four-way compare fan-out parallelized (S35, S36, S28).
- **Generation breadth** — phi-4-mini + gemma-3 recipe registry; the fallback
  ladder walks installed models in registry order (S37, S38).
- **Architecture** — ADR-002 and the extraction of the provider layer into
  `backend/api_agents/` with a CI boundary guard (S40, S41).

### Fixed

- Training failures surface with error text + log tail (red UI box), 425
  preflight when MLX is missing, ~150-word compare answer cap (H3, H4).

## [0.1.0] — 2026-10-01

The first tag: **the full loop — generate → import → train → compare — runs end
to-end** on a Mac (local MLX) and on the shared VPS (hosted + Ollama fallback),
with tests and CI guarding it (S1–S16, 46 tests).

### Added

- FastAPI backend + SQLAlchemy/Alembic + JWT auth + ownership authorization;
  full dataset/QA-pair CRUD; the seven ERD entities.
- QLoRA fine-tuning via mlx-lm on Apple Silicon (Llama 3.2 1B default, 3B
  optional), background runs with status tracking, live loss curve on Train.
- LLM-generated Q&A pairs from a plain-English use case (Anthropic → OpenAI →
  Ollama fallback ladder) + Hugging Face import + CSV/JSONL upload.
- Four-way Compare chat (fine-tuned vs base vs two hosted pickers, optional
  Ollama column) with multi-turn transcripts.
- The Mac surface: `llmtuner up/doctor/app/bundle/menubar`, icon pipeline,
  `LLM Tuner.app`, Chrome-app floating window (S2, S5–S7).
- Team lanes (`API_SERVICE_TOKENS`), `GET /api/status`, keepalive cron, signup
  rate limit, `LOCAL_MODE` loopback bind guard (S3, S8, S15).
- React + TypeScript + Vite web shell; GitHub Actions CI; README + screenshots
  (S4, S9, S10, S11–S14).

## Policy

- **Version surfaces lockstep** — `main.py`, OpenAPI, the CLI
  (`PYTHONPATH=cli python -m llmtuner --version`), and
  `frontend/package.json` always agree, pinned by test (S74).
- **GA gating** — `v0.2.0` cuts when the Mac-verify board is ticked or waived in
  writing (see `docs/MAC-VERIFY.md` and the S92 gate row).
