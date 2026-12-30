# Architecture

How the LLM Fine Tuner & Agent Tester fits together: the system layout and
the flow of data between pieces.

**Rewritten 2026-12-26 (S120)** against the shipped v0.2 code — the previous
version was the September v0.1 sketch: it claimed the database was
**PostgreSQL** (it is SQLite), said the bridge/Phase 6 did not exist yet,
and its diagrams carried "detailed once routers exist" placeholders that
routers outlived by three months. Every claim below is readable in the tree
(file paths cited inline).

## System overview

Two machines, one protocol. The hosted hub serves the web shell, the
account, and the dataset/chat truth; the Mac owns the compute and the bytes.

````mermaid
flowchart LR
    B[Browser: React + TypeScript SPA] -->|HTTPS :8090| HUB[FastAPI hub - uvicorn, single worker]
    HUB --> DB[(SQLite ~/.llmtuner/app.db - alembic)]
    HUB --> AG[api_agents package]
    AG --> OAI[OpenAI / Anthropic APIs]
    AG --> OL1[Ollama on the hub host]
    HUB <-->|wss /companion/ws - dial-out from the Mac| C[Mac companion - companion/companion.py]
    C --> MLX[mlx-lm training - Apple Silicon]
    C --> OL2[Ollama on the Mac - serve/fuse]
    K[keepalive cron - flock, 10-min tick] -.->|health + restart| HUB
````

- **The hub** (`backend/main.py`) is one uvicorn process on :8090, started
  and health-checked by `scripts/keepalive.sh` (`/health` probe, DOWN →
  restart, logged to /tmp/llmtuner-keepalive.log). The S25 bridge state is
  *in-process by design* (live sessions + job futures); the single-worker
  shape is the contract — multi-worker deploys must move `SESSIONS/RESULTS`
  to shared state first (`core/bridge.py` docstring).
- **The Mac** runs the FastAPI app itself in `LOCAL_MODE=true`
  (`core/security.py` + `cli/llmtuner up`) or dials the companion
  (`cli/llmtuner companion --pair --hub URL`, S49) which connects
  **outbound** to `wss://HOST/companion/ws` — the hub never reaches into a
  laptop (ADR-001, Phase 6 hybrid decision).
- **The database is SQLite** at `~/.llmtuner/app.db` (`config.py::resolved_
  database_url`); a hosted `DATABASE_URL` (Postgres) is honored if provided
  but is a deferred migration, not today's reality. Schema is managed by
  alembic, linear chain, head `e5a9c3d7b481` — see ERD.md for the table map.

## Backend layers (the middleware onion, actual registration order)

`main.py` wires pure-ASGI middleware after the router layer, so the LAST
registered is the OUTERMOST. The real stack, inside-out:

````mermaid
flowchart TD
    REQ[Request] --> M1[metrics: latency log line + p50/p95 window - S69, OUTERMOST]
    M1 --> M2[security_headers: CSP + nosniff + DENY + no-referrer - S44]
    M2 --> M3[bind_guard: LOCAL_MODE must stay loopback - S15]
    M3 --> R[API router - 12 routers incl. search, pinned against the real app since S74]
    R --> A[auth dependency: JWT user / service lane / local-mode bypass]
    A --> S[Pydantic schemas: validate request]
    S --> L[Route logic: owner-or-public read gate S31, lane 403 gate S8, 404-no-leak]
    L --> O[SQLAlchemy models]
    O --> DB[(SQLite)]
    R -.->|no route matched| SPA[static_serve.mount_spa: SPA fallback + JSON 404 for /api/* - last]
````

- **Auth is three-way** (`core/security.py`): user JWTs (HS256, bcrypt 2b/12
  checked *directly* — passlib retired at S54), service-lane tokens
  (`API_SERVICE_TOKENS`, synthetic `lane-*` identities, S8), and the
  `LOCAL_MODE` bypass token for the Mac (S15/S16). Rate-limit windows
  (`core/rate_limit.py` + per-peer pair window in `routers/bridge.py`)
  share the process lifetime — restart clears them.
- **Every new router must be asserted against the REAL `main.app`** — the
  S74 mount bug (search router imported but never mounted while fixtures
  mounted it themselves) is pinned by `tests/test_month_close_s74.py`.
- **Docs pages are ours, not stock**: `docs_url=None/redoc_url=None` so the
  branded `/docs` + `/redoc` + `/docs.css` from `core/docs_theme.py` answer
  (S100/S101 — theme follows the app cookie/query, CSP exempt for the CDN
  origins only).

## The companion bridge (Phase 6, the heart of v0.2)

````mermaid
sequenceDiagram
    participant W as Web shell
    participant H as Hub (core/bridge.py)
    participant M as Mac companion
    W->>H: POST /api/bridge/pair (one-time token, body-only)
    M->>H: dial wss /companion/ws, hello frame (protocol llmtuner-companion/0, token, capabilities)
    H-->>M: welcome (scopes) — unknown/revoked: error frame + close, one shared 401 wording
    W->>H: POST /api/bridge/permissions/{id}/train|fuse|serve (202 + job id, never holds the request)
    H->>M: {"type":"job", kind, payload} over the live socket
    M->>M: run via training.runner / export / ollama pull — subprocess
    M-->>H: event frames (train: loss in bounded 80-point chunks vs the 1 MiB ws cap)
    M-->>H: result frame; artifacts report after connect + train/fuse (S110, ≤8 MiB files only get sha256)
    W->>H: GET /api/bridge/jobs (owner polling — no request held open for hours)
````

- **Consent lives in `bridge_permissions`** (S25): scoped (`status/train/
  fuse/export/serve`), revocable; revoke hard-closes the socket and flips
  pending jobs to failed on the spot (S50 `_fail_pending_jobs`). The gate
  order on every door is pinned: 404-no-leak → revoked 409 → DB-grant 403 →
  no-live-session 409 → paired-before-grant 403 (S113).
- **The data split rule (S26)**: the hosted DB owns the *account* and
  metadata only; adapter/GGUF/fused/trainlog bytes stay on the device that
  produced them. `device_artifacts` rows are pointers — `device_path` is
  display-only, the hub never opens it. Fused runs leave a bounded
  `fuse-attempts.log` paper trail on the Mac (S115, issue #46 evidence).
- **Job timeouts** (`routers/bridge.py`): probe 20 s; train 2 h 10 m; fuse
  1 h 10 m; serve 2 h 10 m. A companion that vanished fails its queued jobs
  immediately rather than letting them rot to timeout.

## Training pipeline (local half)

````mermaid
sequenceDiagram
    participant U as User (Train page)
    participant API as FastAPI
    participant Q as Queue guard (S59)
    participant J as Background job
    participant X as mlx-lm subprocess
    U->>API: POST /api/training-runs
    API->>Q: same user already queued/running? → 409 naming the blocker
    API->>API: 425 MLX preflight on a machine that can never train (H3)
    API->>J: schedule run_training, status queued→running
    J->>X: mlx_lm.lora (QLoRA on the 4-bit catalog base, iters/rank/alpha persisted S33)
    X-->>J: train.log streamed (loss points → LossChart, S4/S51)
    J->>X: fuse adapter onto the bf16 twin (S26/S103 catalog map), export GGUF
    J-->>API: run completed, error_message persisted on failure (#42 → S29/S96 explainer)
    U->>API: GET /api/training-runs/{id}/losses · /explain · explain-llm
````

- The training workspace is `backend/_training_runs/<id>/` (runner.py
  `TRAINING_ROOT`); `DELETE` prune (S107) removes it best-effort and reports
  the truth (`removed|failed|absent`), cascading model → sessions → messages,
  never the dataset.
- **Base models are a gated catalog** (`training/models.py`, S103): 7 repos,
  3 families (Llama 3.2 / Qwen2.5 / Gemma 3), each a 4-bit MLX repo + its
  bf16 fuse twin; `FUSE_BASE` in `training/export.py` is *generated from*
  the catalog — one table, no drift. Unknown model → 400 before anything
  starts.

## Compare chat flow

One prompt fans out to up to **five columns** — the fine-tuned model, its
vanilla base, two hosted peers, and an optional local Ollama model (S13).
The fan-out (`api_agents.fan_out`, ThreadPoolExecutor + thread-barrier test,
S28) lives behind the ADR-002 boundary: `api_agents` may not import
models/schemas/database/core.security at all (`tests/test_api_agents_boundary_s41.py`
guards the 4 import-cut rules) — the Mac companion can import it without
FastAPI or SQLAlchemy in sight.

Per turn (`routers/chat.py`): history is rebuilt from stored rows, error
rows (S75) and never-replayed failures excluded; each column's replay is
capped by `_trim_history` (S99 — newest 8 turns, then a 12 000-char budget,
the newest turn never dropped) so long sessions fit small local windows,
with `context_trim` counts surfaced in the UI; replies and per-column
failures are persisted (user prompt = 1 row, one assistant row per column,
`model_label` tagged); thumbs ratings (`rating ±1`, S58) drive the session
leaderboard arithmetic server-side. Sessions are resumable:
`GET /api/chat-sessions` reports `message_count` + the stored picks (S98).

## Frontend

Vite + React + TypeScript SPA (`frontend/`), built to static files served by
the hub behind `ProtectedRoute` (token in localStorage; `api.ts` is the
single door — JWT attach, 401→/login redirect, `ApiError.status` since
S109). 15 pages (Datasets/DatasetDetail/Train/History/Compare/Models/Library
/LibraryDatasetDetail/Bridge/Settings/Guides/Welcome/GetStarted/Login/
Signup) + components shared across them (LossChart S51, RunExplainer S112,
ServePanel S106, CommandPalette S68, UserMenu, VuMeter, ConfirmDialog).
Charts and the palette are dependency-free SVG/DOM — no chart library enters
the bundle. Theme: three-state system→light→dark (`theme.ts`, S101), painted
before React mounts and mirrored to a cookie so the branded docs match.

## Ops reality (the VPS team instance)

- `scripts/keepalive.sh check` on a 10-min flock-guarded cron tick; runbook,
  post-restart checklist and the drift detector in `docs/PUBLIC-INSTANCE.md`
  (S55).
- `scripts/backup_db.sh`: online SQLite backup API + integrity check +
  14-snapshot rotation, daily 04:00 **box-local (PT)** — crontab fires in the
  box's timezone; snapshot filenames are UTC-stamped by the script
  (S46; restore drill proven — cron line re-proven actually installed
  2026-12-29 after S123 found it missing for 53 days, and first scheduled
  run proven 2026-12-30; receipts in `docs/BACKUP.md`).
- TLS: `scripts/tls_selfsigned.sh` / `tls_certbot.sh`, Caddy-vs-nginx
  decision recorded in `docs/EDGE-TLS.md` (S47) — edge TLS is planned,
  today's :8090 is plain HTTP on the VPS.
- Observability: every HTTP request logs one `latency method=… ms=…` line
  into the same stream keepalive tails; `/api/status` carries the p50/p95
  window (S69). `/health` is exempt from the window and is the probe.
- Version lockstep (main.py == openapi == CLI `__version__` ==
  package.json == git tag) is a test, not a habit — pinned since S74,
  changelog history in `CHANGELOG.md` since S119.

## Data model

See [ERD.md](ERD.md) for the full entity diagram, column timeline and
authorization gates.
