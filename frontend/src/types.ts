// Frontend mirrors of the backend Pydantic schemas. One place to keep the
// API contract typed, so every screen gets autocomplete and compile-time checks.

export type Dataset = {
    id: number;
    user_id: number;
    name: string;
    description: string | null;
    source: string;
    use_case_prompt: string | null;
    visibility: string; // S31/S32: "private" (default) | "public"
    created_at: string; // JSON has no Date type; ISO string over the wire
    updated_at: string | null;
};

export type TrainModel = {
    // S103: one row of the base-model catalog (GET /api/training-runs/models).
    // repo is what the run stores; approx_disk_mb is the 4-bit download size.
    repo: string;
    label: string;
    family: string;
    params: string;
    approx_disk_mb: number;
    note: string;
    is_default: boolean;
};

export type TrainingRun = {
    id: number;
    user_id: number;
    dataset_id: number;
    base_model: string;
    method: string;
    iters: number;
    learning_rate: number | null;
    lora_rank?: number;    // S33 (#35); absent on runs predating the panel
    lora_alpha?: number;
    status: string; // queued | running | completed | failed
    // S59 shipped queue_position on every TrainingRunOut; S109 is the web
    // finally reading it. 1-based FIFO rank while queued; null otherwise.
    queue_position?: number | null;
    error_message?: string | null; // set when status is failed (#42)
    created_at: string;
    completed_at: string | null;
};

// S35/S36 (#36): run history — one summary row per run from
// GET /api/training-runs/history (dataset name denormalized, final loss =
// last train.log point; null until a run logs its first iteration).
export type TrainingRunHistory = {
    id: number;
    dataset_id: number;
    dataset_name: string;
    base_model: string;
    method: string;
    iters: number;
    status: string; // queued | running | completed | failed
    final_loss: number | null;
    created_at: string;
    completed_at: string | null;
};

// S29 (issue #33): one human-readable reading of a failed run's error text,
// from GET /api/training-runs/{id}/explain.
export type ErrorExplanation = {
    title: string;
    cause: string;
    fix: string;
};

// S96 (ROADMAP "Training error explainer"): merged answer from
// POST /api/training-runs/{id}/explain-llm — rule entries first, then the
// model's reading; source tags provenance so "AI" never masquerades as the
// deterministic map. llm_used=false + error is the honest degraded shape.
export type ExplainedEntry = ErrorExplanation & { source: "rule" | "llm" };
export type ExplainLlmResult = {
    entries: ExplainedEntry[];
    llm_used: boolean;
    cached: boolean;
    error: string | null;
};

// One point on the live loss curve, parsed from train.log by
// GET /training-runs/{id}/losses (S11, issue #4).
export type LossPoint = {
    step: number;
    loss: number;
};

export type FineTunedModel = {
    id: number;
    user_id: number;
    training_run_id: number;
    name: string;
    base_model: string;
    gguf_path: string | null;
    format: string | null;
    size_mb: number | null;
    status: string;
    visibility: string; // S31/S32: "private" (default) | "public"
    created_at: string;
};

export type ChatSession = {
    id: number;
    user_id: number;
    fine_tuned_model_id: number;
    title: string | null;
    compare_model_a: string | null;
    compare_model_b: string | null;
    compare_ollama_model: string | null; // S13: optional fifth column, null = off
    created_at: string;
    message_count?: number; // S98: filled by GET /chat-sessions (recent-compares strip)
};

export type ChatMessage = {
    id: number;
    chat_session_id: number;
    role: string;
    model_label: string | null; // fine_tuned | vanilla | openai | anthropic | ollama (null for user)
    content: string;
    status?: string | null; // S75: "error" = persisted per-column failure (content is the reason); null = normal reply
    rating?: number | null; // S58: 1 = 👍, -1 = 👎, null = unrated (only on answered replies)
    created_at: string;
};

// S58: session leaderboard — one row per compare column that has answered.
export type ColumnScore = {
    label: string;
    up: number;
    down: number;
    net: number;
    replies: number;
    rated: number;
};

export type SessionScores = {
    session_id: number;
    total_rated: number;
    scores: ColumnScore[];
};

export type ChatTurn = {
    messages: ChatMessage[];
    // Per-column failure reasons for this turn: label -> message.
    errors: Record<string, string>;
    // S99: context-window management. label -> number of OLDEST stored turns
    // dropped from that column's REPLAY this send. Only what the model saw
    // was trimmed — the transcript in `messages` is always the full record.
    context_trim?: Record<string, number>;
};

export type QAPair = {
    id: number;
    dataset_id: number;
    question: string;
    answer: string;
    created_at: string;
};

// S56: dedupe + cross-dataset merge payloads (mirror schemas/dataset.py).
export type DedupeGroup = {
    question: string;
    answer: string;
    kept_id: number;
    removed_ids: number[];
};

export type DedupeResult = {
    dry_run: boolean;
    total_pairs: number;
    unique_pairs: number;
    removed: number;
    duplicate_groups: number;
    groups_preview: DedupeGroup[];
    preview_truncated: boolean;
};

export type MergeResult = {
    dry_run: boolean;
    target_dataset_id: number;
    source_dataset_id: number;
    moved: number;
    skipped_duplicates: number;
    source_remaining: number;
};

// S25 (issue #28): one explicit, scoped, revocable grant of the user's Mac
// hardware. `token` exists only on the create response (shown once); the
// server keeps just its hash. `online` reflects the live hub session.
export type BridgePermission = {
    id: number;
    name: string;
    scopes: string[];
    status: string; // active | revoked
    online: boolean;
    last_capabilities: Record<string, unknown> | null;
    last_seen_at: string | null;
    created_at: string | null;
    revoked_at: string | null;
};

export type BridgePermissionCreated = BridgePermission & { token: string };

export type BridgeProbeResult = {
    ok: boolean;
    status: string;
    data: Record<string, unknown>;
    detail: string;
};

// S50: the train handoff. The POST accepts and returns a job id; the browser
// polls GET /api/bridge/jobs/{id} for the streamed events + loss curve.
export type BridgeTrainAccepted = {
    job_id: string;
    kind: string;
    status: string;
    companion: string;
    summary: string;
};

export type BridgeJobEvent = {
    stage: string;
    detail: string;
    ts: number;
};

export type BridgeTrainJob = {
    job_id: string;
    permission_id: number;
    kind: string;
    status: string; // sent | awaiting_result | done | failed
    detail: string;
    summary: string;
    started_at: number;
    elapsed_s: number;
    online: boolean;
    events: BridgeJobEvent[];
    losses: LossPoint[];
    result: Record<string, unknown>;
};

// S113: response shape of a handoff dispatch (train/fuse/serve) — the job
// id to poll, not a result. The hub never holds the request open.
export type BridgeJobAck = {
    job_id: string;
    kind: string;
    status: string;
    companion: string;
    summary: string;
};

export type BridgeJobSlim = {
    job_id: string;
    permission_id: number;
    kind: string;
    status: string;
    detail: string;
    summary: string;
    started_at: number;
    elapsed_s: number;
    online: boolean;
    loss_points: number;
};

// S26 ledger, S110 reader: GET /api/bridge/artifacts. Pointers only — the
// bytes never left the device that produced them (device_path is a
// display-only string the hub never opens).
export type DeviceArtifact = {
    id: number;
    permission_id: number;
    device_name: string | null;
    device_online: boolean;
    device_run_id: number;
    kind: string; // adapter | fused | gguf | trainlog
    name: string;
    base_model: string | null;
    size_bytes: number | null;
    sha256: string | null;
    device_path: string | null;
    first_reported_at: string | null;
    last_seen_at: string | null;
};

// S32 (sharing 2): GET /api/library — read-only view of everything S31 made
// public. Owner is a display label, never an email or ID.
export type LibraryDataset = {
    id: number;
    name: string;
    description: string | null;
    source: string;
    owner: string;
    created_at: string;
};

export type LibraryModel = {
    id: number;
    name: string;
    base_model: string;
    status: string;
    size_mb: number | null;
    owner: string;
    created_at: string;
};

export type LibraryPayload = {
    datasets: LibraryDataset[];
    models: LibraryModel[];
};

// S53 (library 2): GET /api/library/datasets/{id} — read-only community
// detail view of one public dataset. Bounded Q&A preview (pair_count is the
// true total; truncated says the preview was trimmed) plus the owner
// profile line. No contact fields, no mutation affordances.
export type LibraryOwner = {
    name: string;
    public_datasets: number;
    public_models: number;
    member_since: string;
};

export type LibraryDatasetDetail = {
    dataset: {
        id: number;
        name: string;
        description: string | null;
        source: string;
        use_case_prompt: string | null;
        created_at: string;
    };
    pairs: { id: number; question: string; answer: string }[];
    pair_count: number;
    truncated: boolean;
    owner: LibraryOwner;
};

// S64 (Settings): GET /api/auth/session — what is this connection running
// on. `mode` is the truth, not a guess: a signed user JWT, a service-lane
// opaque token (S8), or the local-mode bypass (Phase 6). Never token bytes.
export type SessionInfo = {
    mode: "jwt" | "service_lane" | "local" | "other";
    subject: string | null;
    algorithm: string;
    expires_at: string | null;
    expires_in_seconds: number | null;
    jwt_ttl_minutes: number;
    local_mode: boolean;
    lane: string | null;
};

// S64: POST /api/auth/password response. jwt_ttl_minutes carries the
// honest "other devices stay signed in this long" window (stateless JWTs).
export type PasswordChangeResult = {
    changed: boolean;
    jwt_ttl_minutes: number;
};

// S68 (Search 2): mirrors of the S67 FTS5 response shapes for GET /api/search.
// Snippets carry '[' … ']' marks around matched terms — the UI parses them
// into <mark> spans, never innerHTML. score is BM25 (higher = better) and is
// ranking-only. is_mine is the ONLY owner fact that ships: never an id/email.
export type SearchDatasetHit = {
    id: number;
    name: string;
    description: string | null;
    source: string;
    visibility: string;
    is_mine: boolean;
    name_snippet: string;
    description_snippet: string;
    score: number;
};

export type SearchPairHit = {
    id: number;
    dataset_id: number;
    dataset_name: string;
    visibility: string;
    is_mine: boolean;
    question: string;
    question_snippet: string;
    answer_preview: string;
    answer_snippet: string;
    score: number;
};

export type SearchResults = {
    query: string;
    fts_query: string;
    limit: number;
    datasets: SearchDatasetHit[];
    pairs: SearchPairHit[];
};

// S105: mirrors GET /api/auth/export (schema "llmtuner-account-export/1",
// shipped in S104). The UI reads user + counts to render the "what you get"
// line and to gate the download; the section rows ride through to the file
// untouched, so they stay loosely typed — the download never reshapes data.
export type AccountExportCounts = {
    datasets: number;
    qa_pairs: number;
    training_runs: number;
    fine_tuned_models: number;
    chat_sessions: number;
    chat_messages: number;
    bridge_permissions: number;
    device_artifacts: number;
};

// S106: mirrors GET /api/fine-tuned-models/{id}/modelfile (S62). One shape for
// both answers: has_gguf=true carries the rendered Modelfile + the exact
// create command; has_gguf=false carries the honest hint instead (the GGUF
// conversion hasn't happened yet on that machine — S26 bytes stay local).
export type Modelfile = {
    ollama_tag: string;
    has_gguf: boolean;
    modelfile: string | null;
    source: string;
    hint: string | null;
    create_command: string | null;
};

export type AccountExport = {
    schema: string;
    exported_at: string;
    note: string;
    user: { id: number; email: string; display_name: string | null; created_at: string | null };
    datasets: Record<string, unknown>[];
    training_runs: Record<string, unknown>[];
    fine_tuned_models: Record<string, unknown>[];
    chat_sessions: Record<string, unknown>[];
    bridge_permissions: Record<string, unknown>[];
    device_artifacts: Record<string, unknown>[];
    counts: AccountExportCounts;
};
// S107: prune the shelf — one report shape for every destructive cascade.
// Returned by DELETE with ?dry_run=true (preview, writes nothing) and by the
// committed call; the UI confirms with exactly these numbers (S56 pattern).
export type PruneResult = {
    kind: "training_run" | "fine_tuned_model" | "chat_session";
    id: number;
    dry_run: boolean;
    models_deleted: number;
    sessions_deleted: number;
    messages_deleted: number;
    // Run prunes only: absent | present | removed | failed. null otherwise.
    workspace: string | null;
};
