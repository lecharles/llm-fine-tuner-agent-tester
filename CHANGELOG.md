# Changelog

All notable changes to **LLM Tuner** — the fine-tune, test, and serve loop for
small models on your own Apple Silicon Mac, with an optional hosted web shell.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and
the project adheres to [Semantic Versioning](https://semver.org/). Development
happens in slices (`S##`) burned on the commit train — the full record lives in
[`docs/COMMIT-TRAIN.md`](docs/COMMIT-TRAIN.md) (Sept–Oct),
[`docs/COMMIT-TRAIN-NOVEMBER.md`](docs/COMMIT-TRAIN-NOVEMBER.md), and
[`docs/COMMIT-TRAIN-DECEMBER.md`](docs/COMMIT-TRAIN-DECEMBER.md). Release notes
carry the deep story:
[v0.1.0](docs/RELEASE-v0.1.0.md) ·
[v0.1.1](docs/RELEASE-v0.1.1.md) ·
[v0.2.0-rc](docs/RELEASE-v0.2.0-rc.md).

## [Unreleased] — on the road to v0.2.0 GA (since 2026-12-01)

Twenty-three slices shipped after the `v0.2.0-rc` tag (S96–S118, self-drafted
while the December calendar awaits GO). The suite grew 272 → 382 tests;
`tsc --noEmit` and `vite build` stayed clean at every commit.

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

### Changed

- `docs/MAC-VERIFY.md` synced to the shipped truth: board now **21 rows** —
  S103/S107 (S108), S110 (S111), S113 (S114), S115 (S116) joined with full
  recipes; run-order and GA-gate cross-refs repaired at each step.
- `docs/BRIDGE.md` rewritten end to end to describe the bridge that actually
  shipped — pairing, the four handoff doors, bridge memory, the fuse paper
  trail, and only-honest limits (S117).
- `README.md` rewritten for v0.2: the front window finally matches the house —
  bridge, catalog, search/⌘K, guides, export/erase, prune, ops story (S118).

### Fixed

- Two interrupted train runs (12-13 and 12-16) were taken over, verified, and
  closed before commit: S107's missing `ConfirmDialog` render + prune CSS, and
  S110's zero test coverage (14 new artifact-scan tests) — both noted "taken
  over" in the ledger.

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
