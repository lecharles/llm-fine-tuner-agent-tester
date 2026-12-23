# The opt-in bridge (S25 → S115)

Phase 6's trust boundary, per `docs/ADR-001-phase6-hybrid-vs-local-first.md`:
the hosted web shell may use a user's Mac hardware **only** through an
explicit, scoped, revocable grant. Nothing else talks to a companion.

This document is the shipped bridge — written at S117 with every claim read
back off the code and UI as it exists today (S25 consent, S26 split, S49
pairing, S50 train handoff, S110 memory, S113 fuse/serve doors, S115 fuse
paper trail).

## How it works

1. **Consent** — the user opens **Bridge** in the web shell, names a device,
   and ticks the job kinds (scopes) the Mac may run:
   `status · train · fuse · export · serve`. The POST returns a one-time
   pairing token (`br1-…`); only its sha256 is stored.
2. **Pairing (S49 paste flow)** — on the Mac, the Bridge page leads with one
   copyable command:

   ```bash
   llmtuner companion --pair --hub https://<host>
   ```

   The token is pasted at a hidden prompt (`getpass`, or piped on stdin),
   redeemed against `POST /api/bridge/pair` (token in the **body** only — it
   IS the consent proof, no JWT; the answer never distinguishes unknown from
   revoked, sharing one 401 wording; failures burn a per-peer sliding window
   of 12/min → 429 with `Retry-After`, a success clears it; the token is
   never re-echoed), and the successful pairing is saved to
   `~/.llmtuner/pair.json` (0600 — the token never enters argv, the process
   list, or shell history). `llmtuner companion --status` prints the saved
   pairing with the token masked tail-only. The raw-env fallback still works:

   ```bash
   LLMTUNER_PAIRING_TOKEN=*** python companion/companion.py \
       --hub wss://<host>/companion/ws --name studio-mac
   ```

   Either way the companion **dials out** over one WebSocket
   (`/companion/ws`) — no ports are ever opened on the Mac. The token rides
   inside the `hello` frame (protocol `llmtuner-companion/0`, plus name and
   a live capabilities probe); the hub matches it against an *active*
   permission and answers `welcome` with `granted_scopes`. A token with no
   matching active grant gets an `error` frame and a closed socket — there
   is no implicit-accept path. The Bridge page shows an **online** badge
   within one page tick (~15 s).
3. **Scoped dispatch** — the hub only sends `job` frames whose kind is in
   the grant's scopes (`core/bridge.py`). Every door and its consent rule
   are in the table below; the read-only **Probe** button exercises the
   `status` scope: job out, event stream in, exactly one result back.
4. **Revocation** — **Revoke** (Bridge page or Settings, S64) flips the row
   to `revoked`, stamps `revoked_at`, force-closes the live socket on the
   spot (code 4001), and fails its queued/awaiting jobs immediately
   (`_fail_pending_jobs`) instead of letting them idle to their timeout.
   A revoked token can never re-pair; the companion exits (code 2) on a hub
   rejection instead of retry-looping. Re-pairing requires a brand-new grant.

## The handoff doors

Four kinds leave the hosted side as real work on the Mac. The compute doors
(train · fuse/export · serve) share one contract: **202 + a job id, the
HTTP request is never held open** — the web shell polls
`GET /api/bridge/jobs` (newest first) and `/api/bridge/jobs/{id}`; progress
`event` frames fold into the record (in-memory, bounded at
`MAX_TRACKED_JOBS = 200`; restart clears it, same life as the sessions
beside it). The `status` probe is the one synchronous read: it awaits the
result inside the request (20 s cap).

| Scope | Web surface | Endpoint | Payload | Timeout |
|-------|-------------|----------|---------|---------|
| `status` | Bridge page **Probe** | `POST …/permissions/{id}/probe` | — | 20 s, awaited |
| `train` | **Train on this Mac** on the Train page (S50) | `POST …/permissions/{id}/train` | `dataset_id` + `iters` (mirrors the S33 create bounds; the hosted dataset's pairs ride inside the job — the companion writes them locally as a `bridge`-source dataset, no pre-sync) | 2 h 10 m |
| `fuse` **or** `export` | **Fuse on this Mac** on a completed Mac-train card, and on the pointer ledger's adapter rows (S113 — that row survives a hub restart, so the door is durable) | `POST …/permissions/{id}/fuse` | `run_id` — the **device-local** run id (what the train result reports and what S26 pointers carry; hosted ids mean nothing to the Mac) | 1 h 10 m |
| `serve` | **Pull into Ollama** on each serve-scoped device card (S113) | `POST …/permissions/{id}/serve` | `model` — an Ollama tag, validated hub-side **before any frame is built** (first char alphanumeric, then `[A-Za-z0-9._/@:-]`, ≤120; spaces/quotes/shell metachars 422) | 2 h 10 m |

Consent gate order, identical on every door (pinned by the S113 tests):
a permission that isn't yours 404s with the ghost-id wording (S31
no-leak) → revoked 409 → the **DB grant** missing the scope 403 *before*
anything is dispatched → no live session 409 → a live session that paired
**before** the scope was granted 403 ("re-pair to pick up the fresh
grant" — the scopes cached on the session reflect the pairing moment).

`fuse` and `export` share one companion implementation upstream
(`job_fuse`), so either scope honestly gates the fuse door; the frame
carries whichever scope the grant actually lists, keeping the live-session
check meaningful for old pairings that granted `export` alone. The serve
door runs `ollama pull <tag>` on the Mac, then verifies the tag against the
device's `/api/tags` and streams pull progress back as job events.

Loss streaming is bounded: the companion folds train progress into chunks
of `LOSS_CHUNK_POINTS = 80` points per frame, so the 1 MiB websocket cap
is never at risk on a long run (S50).

## Bridge memory (S110)

A paired companion reports **what the Mac holds** — on connect and after
every train/fuse job — as an `artifacts` frame the hub validates and acks
(`{"type":"artifacts_ack", ok, stored}`). The rules keep the split honest:

- Metadata only: `device_run_id`, `kind` (`adapter|fused|gguf|trainlog`),
  `name`, `base_model?`, `size_bytes?`, `sha256?`, `device_path?`
  (display-only, capped 500 chars).
- `sha256` is computed only for files ≤ `SHA_MAX_BYTES` (8 MiB) — a
  multi-GB fused model is **never opened** to fingerprint it.
- At most 60 items per report; an empty manifest sends nothing; any failure
  in the scan collapses to a log line — a report never costs a user their
  job result (fire-and-forget by construction).
- Rows upsert by (permission, device_run_id, kind), so re-reports refresh
  pointers instead of duplicating them.

The Bridge page renders both shipped tables as readers: **Recent Mac jobs**
(status, streamed loss replay, failure detail — an open card pulses faster
than the 15 s page heartbeat) and **What lives on your Mac** — the S26
pointer ledger with a per-row **Forget** (confirm-gated). Forget is
pointer-only — there are no hosted bytes to delete, and that is the point;
on the next reconnect the companion re-reports whatever is still on disk.

## The fuse paper trail (S115, issue #46)

Every dispatched fuse leaves evidence **on the Mac**: one delimited block
per attempt in `backend/_training_runs/<run>/fuse-attempts.log` —
outcome · timestamp · pid · rc · stdout/stderr clipped per stream (64k chars
each, with a `[clipped]` marker) — capped at 1 MiB with exactly
one-generation rotation (`.log.1`). A 60-minute `TimeoutExpired` is caught
**inside** the job handler so a hung fuse's partial output still survives
to the record. The record is written **before** the result frame; a torn
run leaves no half-written block. The hub-side payoff: a failed fuse job's
detail now carries the tail of the export-side `fused_model/fuse.log` —
the real mlx reason, not the exit-code shrug — plus the trail path, and the
Bridge failed-job card renders both.

## Data split (S26): bytes stay on the Mac

Phase 6 rule: the hosted database owns the **account** (users, datasets,
Q&A pairs, chat, run history, these grants, and the artifact pointers
above) and only ever **metadata pointers** to device artifacts — adapters,
fused models, GGUFs, train logs.

- `GET /api/bridge/artifacts` lists **my** pointers (with device name +
  online flag); `DELETE /api/bridge/artifacts/{id}` forgets one.
- `device_path` is display metadata. Hosted code never opens, stats, or
  serves it; no hosted endpoint accepts a device path as input. Existing
  `fine_tuned_models.gguf_path` rows from pre-split training were created by
  on-device (LOCAL_MODE) backends, where the path IS local — and the
  instance-wide `local_mode` gate (H3 + bind guard) is what keeps that true.

## Where the pieces live

| Piece | File |
|-------|------|
| Grant rows (hashed token, scopes JSON, last seen/capabilities) | `backend/models/bridge.py` |
| Sessions, scope checks, job records + futures, bounds | `backend/core/bridge.py` |
| REST doors (`/permissions`, `…/probe`, `…/train`, `…/fuse`, `…/serve`, `…/revoke`, `/pair`, `/jobs`, `/artifacts`) + WS hub (`/companion/ws`) | `backend/routers/bridge.py` |
| Request/response schemas (`BridgeTrainRequest`, `BridgeFuseRequest`, `BridgeServeRequest` + the tag regex) | `backend/schemas/bridge.py` |
| Consent UI, pairing sheet, job cards, pointer ledger, pull row | `frontend/src/pages/Bridge.tsx` |
| "Train on this Mac" button + live job card | `frontend/src/pages/Train.tsx` (S50) |
| Companion side of the protocol (pairing, jobs, artifacts, trail) | `companion/companion.py` (S24, grown by S50/S110/S115) |
| Paste-pair CLI (`llmtuner companion --pair`) | `cli/llmtuner/companion.py` (S49) |
| Migrations | `7e2b9c4a1f83_add_bridge_permissions.py`, `9b4c1e8d3f60_add_device_artifacts.py` |

## Honest limits (still true)

- Hub state — sessions, job records, the window in `/api/status` — is
  **per-process**. One uvicorn worker serves the VPS team box (see
  `scripts/keepalive.sh`), so a plain dict is correct there; a
  multi-worker deploy must move `SESSIONS`/`JOBS` to shared state first.
- Transport resilience is deliberately simple: the companion redials with
  capped exponential backoff (2^n seconds, capped at 60) after a transport
  drop, and **stops** (exit 2) on a hub rejection — but reconnect
  backoff/jitter polish and a heartbeat-staleness badge are the December
  DRAFT row's (S79), not shipped claims.
- `export` dispatches the same handler as `fuse` — a dedicated export-only
  job kind would be a new kind, not a rename.
- The serve door pulls **base models** into the device's Ollama. Serving a
  *fused* artifact under an Ollama tag is the CLI's job today
  (`llmtuner serve --create`, S62/S70); a web door for it waits on #29,
  and this doc never pretends otherwise.
- The whole Mac half of this document is pending Apple-Silicon
  verification — it is tick-by-tick on `docs/MAC-VERIFY.md`
  (rows 12–14, 19–21 cover pairing, handoff, serve, memory, doors, trail).
