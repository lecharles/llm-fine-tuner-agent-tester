# Entity Relationship Diagram

Data model for the LLM Fine Tuner & Agent Tester app.

**Rewritten 2026-12-26 (S120)** against the shipped ORM (`backend/models/`),
the alembic chain (`backend/alembic/versions/`, head `e5a9c3d7b481`) and the
live :8090 schema — the previous version of this file described the
September v0.1 model (seven entities) and predated the whole Phase 6 story:
no bridge, no artifact ledger, no visibility, no ratings, no FTS. The
embedded diagram below is now the canonical machine-readable form; the
`ERD.png` render is a v0.1-era picture kept only for history (see the note
at the bottom).

The database is **SQLite** (`~/.llmtuner/app.db`, `backend/config.py`); a
hosted `DATABASE_URL` (e.g. Postgres) is honored if set, but nothing shipped
today uses it — the Postgres migration is explicitly deferred (November
ledger tail).

## Entities

```mermaid
erDiagram
    users ||--o{ datasets : owns
    users ||--o{ training_runs : starts
    users ||--o{ fine_tuned_models : owns
    users ||--o{ chat_sessions : opens
    users ||--o{ bridge_permissions : grants
    users ||--o{ device_artifacts : reports
    datasets ||--o{ qa_pairs : contains
    datasets ||--o{ training_runs : trains_on
    training_runs ||--o| fine_tuned_models : produces
    fine_tuned_models ||--o{ chat_sessions : compared_in
    chat_sessions ||--o{ chat_messages : carries
    bridge_permissions ||--o{ device_artifacts : anchors

    users {
        int id PK
        string email UK "login key; lane-*/local identities synthetic"
        string hashed_password "bcrypt 2b/12 direct, no passlib (S54)"
        string display_name "1-60 chars, patchable (S64)"
        datetime created_at
    }
    datasets {
        int id PK
        int user_id FK "indexed (S44)"
        string name
        text description
        string source "manual|hf|generated|seed (S71)|bridge (S50)"
        text use_case_prompt "auto-drafted starter, saved only on Save (S27/S97)"
        string visibility "private|public (S31), indexed"
        datetime created_at
        datetime updated_at
    }
    qa_pairs {
        int id PK
        int dataset_id FK "indexed (S44)"
        text question
        text answer
        datetime created_at
    }
    training_runs {
        int id PK
        int user_id FK "indexed (S44)"
        int dataset_id FK "indexed (S44)"
        string base_model "must be in the S103 catalog (gate = 400)"
        string method "qlora default"
        int iters "was epochs (rename ef840716d6de)"
        numeric learning_rate
        int lora_rank "default 8 (S33)"
        int lora_alpha "default 16 (S33)"
        string status "queued|running|completed|failed"
        text error_message "#42: exception + log tail, feeds S29/S96 explainer"
        datetime created_at
        datetime completed_at
    }
    fine_tuned_models {
        int id PK
        int user_id FK "indexed (S44)"
        int training_run_id FK "UNIQUE - one model per run (S107 cascade)"
        string name
        string base_model
        string gguf_path "DEVICE-LOCAL path (S26): metadata on the hub, real file only on the training Mac"
        string format "gguf"
        int size_mb
        string status "training|ready..."
        string visibility "private|public (S31), indexed"
        datetime created_at
    }
    chat_sessions {
        int id PK
        int user_id FK "indexed (S44)"
        int fine_tuned_model_id FK "indexed"
        string title
        string compare_model_a "pinned per session (S13), read back by S98 resume chips"
        string compare_model_b
        string compare_ollama_model "nullable fifth column (S13, rev 5c8f2a1e9d34)"
        datetime created_at
    }
    chat_messages {
        int id PK
        int chat_session_id FK "indexed (S44)"
        string role "user|assistant (error rows stay assistant, S75)"
        string model_label "which column answered"
        text content
        string status "NULL normal | 'error' persisted failure (S75, rev b7d3f2a8c5e1)"
        int rating "NULL unrated | +1 thumbs-up | -1 thumbs-down (S58, rev d8e4a1c7b392)"
        datetime created_at
    }
    bridge_permissions {
        int id PK
        int user_id FK "indexed (S44)"
        string name "60 chars, the peer label shown in the web"
        text scopes 'JSON list of job kinds: status|train|fuse|export|serve (S25, rev 7e2b9c4a1f83)'
        string token_hash "sha256 of the one-time pairing token, UNIQUE - plaintext never stored (S49)"
        string status "active|revoked - revoke hard-closes the live socket"
        text last_capabilities "hello-frame capabilities, JSON"
        datetime last_seen_at "heartbeat touch (~15 s)"
        datetime created_at
        datetime revoked_at
    }
    device_artifacts {
        int id PK
        int user_id FK "indexed"
        int permission_id FK "the reporting peer"
        int device_run_id "the Mac-local run id (not a hosted FK)"
        string kind "adapter|fused|gguf|trainlog"
        string name "120 chars"
        string base_model
        bigint size_bytes
        string sha256 "only files <= 8 MiB are ever hashed (S110)"
        text device_path "DISPLAY-ONLY (<=500 chars) - the hub never opens it (S26)"
        datetime first_reported_at
        datetime last_seen_at
    }
```

`device_artifacts` carries one UNIQUE constraint —
`(permission_id, device_run_id, kind)` (`uq_device_artifacts_run_kind`) —
so a companion re-reporting after reconnect UPSERTS the pointer row instead
of duplicating it (S110).

## The search mirror (FTS5 virtual tables)

Not ORM models, and never written to directly: `core/fts.py` (S67, rev
`e5a9c3d7b481`) creates two **external-content FTS5** tables over real rows —
`datasets_fts` (name + description) and `qa_pairs_fts` (question + answer),
`tokenize="porter unicode61"`, kept current by six AFTER triggers
(insert/update/delete on each base table). The text lives only in the real
tables; the index stores postings. `GET /api/search` (S67) and the ⌘K
palette (S68) query these; the S84-style union reads stay gated by the same
owner-or-public SQL predicate.

## Column timeline (alembic, linear chain — head `e5a9c3d7b481`)

| Rev | Change | Slice |
|-----|--------|-------|
| `04d1b7ab7806` | initial tables: users, datasets, qa_pairs, training_runs, fine_tuned_models, chat_sessions, chat_messages | early |
| `ef840716d6de` | training_runs `epochs` → `iters` | H4 |
| `3b7c1d9f4a2e` | training_runs.error_message | #42 |
| `5c8f2a1e9d34` | chat_sessions.compare_ollama_model (5th column) | S13 |
| `7e2b9c4a1f83` | bridge_permissions table | S25 |
| `9b4c1e8d3f60` | device_artifacts table | S26 |
| `c3a9d57e2b41` | visibility on datasets + fine_tuned_models | S31 |
| `a41f7c8e2d90` | training_runs.lora_rank / lora_alpha | S33 |
| `f2c9d8e4a715` | list-query indexes (user/visibility/dataset/FK columns) | S44 |
| `b7d3f2a8c5e1` | chat_messages.status (persisted column errors) | S75 |
| `d8e4a1c7b392` | chat_messages.rating (👍/👎 scoring) | S58 |
| `e5a9c3d7b481` | FTS5 search index + triggers | S67 |

## Relationships

- A **User** has many Datasets, TrainingRuns, FineTunedModels, ChatSessions,
  BridgePermissions, and DeviceArtifacts. Every owned row carries
  `user_id`, so authorization can restrict writes to the owner (and, since
  S31, relax *reads* for public rows).
- A **Dataset** has many QAPairs; deleting a dataset removes its pairs.
- A **TrainingRun** belongs to one User and one Dataset; the Dataset is
  *never* collateral damage of run deletion (the data predates the job) —
  S107's prune cascade keeps it.
- A **FineTunedModel** belongs to one TrainingRun (UNIQUE FK = 1:1) and one
  User. Its `gguf_path` is a device-local pointer (S26): on the hosted
  server the file does not exist and is never opened.
- A **ChatSession** belongs to one FineTunedModel and one User and has many
  ChatMessages. One user turn fans out to up to five assistant rows (one per
  column, `model_label` tags them); failed columns persist as
  `status="error"` rows (S75) that render in the transcript but are never
  replayed into model history.
- A **BridgePermission** is the consent record: minted in the web (S49
  pairing), redeemed by the companion's `hello` frame via `token_hash`,
  scoped (`scopes`), revocable (`status`). The hub keeps exactly one live WS
  session per permission id, in-process (S25).
- **DeviceArtifacts** hang off a BridgePermission (the reporting peer) +
  a device-local run id — the metadata half of the split; Forget deletes the
  pointer only, the bytes were never here (S26/S110).

## Authorization gates that ride this schema

- **Read** if owner OR `visibility='public'` (S31); **create/update/delete**
  owner-only. The library is *never* a side door: a private row 404s at
  `/api/library/*` even for its owner (S53), and invisible-vs-nonexistent
  404s are byte-identical wording (the 404-no-leak invariant, fuzzed across
  the whole matrix in S72).
- **Service lanes** (synthetic `lane-*` users, S8) keep read/create/queue
  but are 403-gated out of dedupe/merge/delete/account writes — gate before
  lookup, pinned by S72.
- **Prune cascade** (S107): deleting a run cascades
  model → compare sessions → messages, chunks IN() at 500, never the
  dataset; account erase (S104) walks the same graph owner-scoped.
- **Train queue** (S59): *active* runs are a per-user invariant enforced in
  code (`queued`/`running` statuses), not by a column constraint —
  `queue_position` is computed per request and never stored.

## About ERD.png

`docs/ERD.png` is the September-era image render (four-way compare, pre-
bridge schema) and is **stale by design** — kept only so old doc references
still resolve. The mermaid `erDiagram` above is the canonical source
(GitHub renders it inline); regenerating the picture is operator-window
work, folded into the screenshot intake row (S87, December ledger).
