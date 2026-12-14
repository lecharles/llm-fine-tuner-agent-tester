import { useEffect, useRef, useState } from "react";
import { Send, ThumbsDown, ThumbsUp, X } from "lucide-react";
import { apiFetch } from "../api";
import VuMeter from "../components/VuMeter";
import ConfirmDialog from "../components/ConfirmDialog";
import type { FineTunedModel, ChatSession, ChatMessage, ChatTurn, PruneResult, SessionScores } from "../types";

// The four always-on compare columns, in display order. The backend tags each
// assistant reply with one of these model_label values. S13 (#15) adds a
// fifth, optional "ollama" column that only exists while a model is picked.
const BASE_COLUMNS = ["fine_tuned", "vanilla", "openai", "anthropic"] as const;

// Hardcoded hosted model pickers (S13, #15). The defaults match the backend
// schema defaults in schemas/chat.py, so untouched pickers behave exactly
// like before this feature existed.
const OPENAI_MODELS = ["gpt-4o-mini", "gpt-4o", "gpt-5.5"];
const ANTHROPIC_MODELS = ["claude-opus-4-8", "claude-sonnet-5"];

// Per-column display: a name, a category (your model / baseline / hosted), and
// an accent color. Both hosted columns share the coral, on purpose.
const COL_NAME: Record<string, string> = {
    fine_tuned: "Fine-tuned",
    vanilla: "Vanilla base",
    openai: "OpenAI",
    anthropic: "Anthropic",
    ollama: "Ollama",
};
const COL_CATEGORY: Record<string, string> = {
    fine_tuned: "Your model",
    vanilla: "Baseline",
    openai: "Hosted",
    anthropic: "Hosted",
    ollama: "Local extra",
};
const COL_COLOR: Record<string, string> = {
    fine_tuned: "var(--primary)",
    vanilla: "var(--text-muted)",
    openai: "var(--hosted)",
    anthropic: "var(--hosted)",
    ollama: "var(--info)",
};

// S98: coarse "how old" for the recent-compares chips — no dependency for
// what is a label, not a clock. ISO strings from the API are UTC.
function timeAgo(iso: string): string {
    const secs = Math.max(1, Math.floor((Date.now() - new Date(iso).getTime()) / 1000));
    if (secs < 60) return `${secs}s`;
    const mins = Math.floor(secs / 60);
    if (mins < 60) return `${mins}m`;
    const hours = Math.floor(mins / 60);
    if (hours < 24) return `${hours}h`;
    return `${Math.floor(hours / 24)}d`;
}

// S98: the model picks a session ACTUALLY used, as one mono line — the
// ROADMAP ask ("per-session model choice surfaced in the UI") rendered from
// the stored row, not from picker state, so a reload never rewrites history.
// Old rows can carry null picks (pre-S13 columns); the backend defaults are
// what those sessions fanned out with, so they read as truth, not a guess.
function sessionPicks(s: ChatSession): string {
    const picks = [
        s.compare_model_a ?? OPENAI_MODELS[0],
        s.compare_model_b ?? ANTHROPIC_MODELS[0],
    ];
    if (s.compare_ollama_model) picks.push(`ollama:${s.compare_ollama_model}`);
    return picks.join(" · ");
}

export default function Compare() {
    const [models, setModels] = useState<FineTunedModel[]>([]);
    const [modelId, setModelId] = useState<number | "">("");
    const [prompt, setPrompt] = useState("");
    const [messages, setMessages] = useState<ChatMessage[]>([]);
    const [sending, setSending] = useState(false);
    const [error, setError] = useState<string | null>(null);
    // Hosted-column model pickers (S13, #15): which model each hosted column
    // uses. Applied when the session is created; changing one starts a new
    // session, same rule as swapping the fine-tuned model.
    const [openaiModel, setOpenaiModel] = useState(OPENAI_MODELS[0]);
    const [anthropicModel, setAnthropicModel] = useState(ANTHROPIC_MODELS[0]);
    // Optional fifth column: an installed Ollama model, or "" for off.
    const [ollamaModel, setOllamaModel] = useState("");
    const [ollamaModels, setOllamaModels] = useState<string[]>([]);
    // S58: the session leaderboard (thumbs per column), refreshed after every
    // rating and every turn. null = nothing fetched yet (no session).
    const [scores, setScores] = useState<SessionScores | null>(null);
    // S98: this account's compare sessions, newest-first, picks included —
    // the strip that makes a compare durable past a page reload. Failure to
    // load it is silent (it is history, not the chat itself).
    const [sessions, setSessions] = useState<ChatSession[]>([]);
    // S98: the session object behind the live transcript (create or resume
    // sets it). Kept as state, not just the ref, so the picks line re-renders
    // with it. null = the user has not started or resumed a compare yet.
    const [session, setSession] = useState<ChatSession | null>(null);
    // S98: resume in flight. Distinct from `sending` so the column threads
    // never fake a "thinking" VU meter while only replaying stored messages.
    const [resuming, setResuming] = useState(false);
    // S99: honest tell for context-window management. Set after a send whose
    // replay was trimmed (the models saw fewer turns than the transcript
    // holds); cleared by any untrimmed send, a new session, or a resume.
    const [trimNote, setTrimNote] = useState<string | null>(null);

    // S107: forget-a-compare flow on the recent chips — same discipline as
    // the other prunes: dry_run preview, then the confirm carries the exact
    // transcript numbers, then the chip (and the live view, if it was this
    // session) go.
    const [forgetTarget, setForgetTarget] = useState<ChatSession | null>(null);
    const [forgetPreview, setForgetPreview] = useState<PruneResult | null>(null);
    const [forgetNote, setForgetNote] = useState<string | null>(null);

    async function askForget(s: ChatSession) {
        setForgetTarget(s);
        setForgetPreview(null);
        try {
            setForgetPreview(await apiFetch<PruneResult>(`/chat-sessions/${s.id}?dry_run=true`, { method: "DELETE" }));
        } catch (e) {
            setForgetTarget(null);
            setError(e instanceof Error ? e.message : "Failed to check this compare");
        }
    }

    async function confirmForget() {
        if (!forgetTarget) return;
        const id = forgetTarget.id;
        try {
            const p = await apiFetch<PruneResult>(`/chat-sessions/${id}`, { method: "DELETE" });
            setSessions((prev) => prev.filter((x) => x.id !== id));
            if (sessionRef.current === id) {
                // The live transcript was this session — it is gone now, so the
                // screen resets to a fresh setup (next send creates a new
                // session, exactly like opening Compare cold).
                sessionRef.current = null;
                sessionSetupRef.current = null;
                setSession(null);
                setMessages([]);
                setScores(null);
                setTrimNote(null);
            }
            setForgetNote(`Forgot Compare #${id} and its ${p.messages_deleted} message${p.messages_deleted === 1 ? "" : "s"}.`);
        } catch (e) {
            setError(e instanceof Error ? e.message : "Failed to forget this compare");
        } finally {
            setForgetTarget(null);
            setForgetPreview(null);
        }
    }

    // The session id lives in a ref: it persists across renders and we read it
    // synchronously inside the send handler. null means "no session yet".
    const sessionRef = useRef<number | null>(null);
    // The column setup the current session was created with (fine-tuned model
    // + the three pickers), so we can detect any change.
    const sessionSetupRef = useRef<string | null>(null);
    // The columns container, so we can keep each thread scrolled to the bottom.
    const colsRef = useRef<HTMLDivElement>(null);

    // Load the model picker options.
    useEffect(() => {
        apiFetch<FineTunedModel[]>("/fine-tuned-models")
            .then(setModels)
            .catch((err) => setError(err instanceof Error ? err.message : "Failed to load models"));
    }, []);

    // S13: list the models installed on this machine's Ollama so the compare
    // can offer the optional column. Empty (or a failed call) just means the
    // picker offers nothing to enable — no error, the four columns work alone.
    useEffect(() => {
        apiFetch<{ models: string[] }>("/compare/ollama-models")
            .then((r) => setOllamaModels(r.models ?? []))
            .catch(() => setOllamaModels([]));
    }, []);

    // On every new message (or while a reply is pending), pin each column's
    // thread to the bottom so the latest turn is in view.
    useEffect(() => {
        colsRef.current?.querySelectorAll(".compare-thread").forEach((t) => {
            t.scrollTop = t.scrollHeight;
        });
    }, [messages, sending]);

    // S58: pull the leaderboard. Best-effort by design — the board is a
    // summary, and a failed refresh must never break the chat itself.
    async function refreshScores(sessionId: number) {
        try {
            setScores(await apiFetch<SessionScores>(`/chat-sessions/${sessionId}/scores`));
        } catch {
            /* keep the last known board; the next rating/turn retries */
        }
    }

    // S98: the compare history strip. Silent on failure — the list is
    // memory, not the conversation; a flaky read must never poison the page
    // error (the S56 lesson for optional chrome).
    async function refreshSessions() {
        try {
            setSessions(await apiFetch<ChatSession[]>("/chat-sessions"));
        } catch {
            /* the strip just stays empty */
        }
    }

    // S98: the list loads once; the create path refreshes it after a POST.
    useEffect(() => {
        refreshSessions();
    }, []);

    // S98: resume a stored compare. Everything the session row says becomes
    // the live state: transcript, leaderboard, and the model picks the columns
    // ACTUALLY used (not whatever the pickers defaulted to). A fine-tuned
    // model deleted since then still reads fine — history + ratings work,
    // sending stays disabled until the user picks a real model again.
    async function resumeSession(s: ChatSession) {
        if (s.id === sessionRef.current) return;
        setResuming(true);
        setError(null);
        try {
            const msgs = await apiFetch<ChatMessage[]>(`/chat-sessions/${s.id}/messages`);
            const a = s.compare_model_a ?? OPENAI_MODELS[0];
            const b = s.compare_model_b ?? ANTHROPIC_MODELS[0];
            const oll = s.compare_ollama_model ?? "";
            const known = models.some((m) => m.id === s.fine_tuned_model_id);
            setModelId(known ? s.fine_tuned_model_id : "");
            setOpenaiModel(a);
            setAnthropicModel(b);
            setOllamaModel(oll);
            sessionRef.current = s.id;
            // The setup fingerprint must match what ensureSession() computes
            // for THIS state combo, so the first send after a resume continues
            // the resumed session instead of silently minting a new one.
            sessionSetupRef.current = `${known ? s.fine_tuned_model_id : ""}|${a}|${b}|${oll}`;
            setSession(s);
            setMessages(msgs);
            setScores(null);
            setTrimNote(null); // S99: stored transcripts replay whole; no trim happened
            await refreshScores(s.id);
        } catch (err) {
            setError(err instanceof Error ? err.message : "Failed to load compare");
        } finally {
            setResuming(false);
        }
    }

    // Lazy session: create one only when we first need it (or when the column
    // setup changed since the last session). Returns the session id to use.
    async function ensureSession(): Promise<number> {
        const setup = `${modelId}|${openaiModel}|${anthropicModel}|${ollamaModel}`;
        if (sessionRef.current !== null && sessionSetupRef.current === setup) {
            return sessionRef.current;
        }
        const created = await apiFetch<ChatSession>("/chat-sessions", {
            method: "POST",
            body: {
                fine_tuned_model_id: modelId,
                compare_model_a: openaiModel,
                compare_model_b: anthropicModel,
                compare_ollama_model: ollamaModel === "" ? null : ollamaModel,
            },
        });
        sessionRef.current = created.id;
        sessionSetupRef.current = setup;
        setSession(created); // S98: the picks line renders from the stored row
        setMessages([]); // a new session (first use or setup change) starts a fresh transcript
        setScores(null); // and a fresh scoreboard — old session's ratings don't ride over
        setTrimNote(null); // S99: a fresh transcript has no trim story to tell
        void refreshSessions(); // S98: the strip learns about it (fire-and-forget)
        return created.id;
    }

    async function handleSend(e: React.FormEvent) {
        e.preventDefault();
        if (modelId === "" || prompt.trim() === "" || resuming) return;
        setSending(true);
        setError(null);
        try {
            const sessionId = await ensureSession(); // create-on-first-use
            // POST the prompt; backend threads each column's history, fans out to
            // every column, and returns this turn's messages plus per-column failures.
            const turn = await apiFetch<ChatTurn>(
                `/chat-sessions/${sessionId}/messages`,
                { method: "POST", body: { content: prompt } }
            );
            // S75: failed columns now arrive inside turn.messages as
            // status="error" rows (persisted, survive reload), so the
            // transcript itself is the error display — no separate live-only
            // error state to juggle.
            setMessages((prev) => [...prev, ...turn.messages]);
            setPrompt("");
            // S99: if the backend trimmed the replay, say so in plain words.
            // The worst (most-dropped) column drives the note; the transcript
            // itself is untouched either way. Untrimmed sends clear the tell.
            const dropped = Math.max(0, ...Object.values(turn.context_trim ?? {}));
            setTrimNote(
                dropped > 0
                    ? `Context window: to fit the models' limits, the oldest ${dropped} turn${dropped > 1 ? "s were" : " was"} dropped from what the models replay — not from this transcript. ` +
                      "Every reply above came from the model's most recent turns."
                    : null
            );
            await refreshScores(sessionId); // unrated columns → same counts, fresh replies appear
        } catch (err) {
            setError(err instanceof Error ? err.message : "Send failed");
        } finally {
            setSending(false);
        }
    }

    // S58: thumb one reply. Clicking the thumb that's already lit CLEARS the
    // vote (rating: null); the backend persists and we mirror it locally,
    // then re-pull the board so ranks/counts come from the server (single
    // source of truth — no client-side arithmetic to drift).
    async function rate(m: ChatMessage, value: 1 | -1) {
        const sessionId = sessionRef.current;
        if (sessionId === null) return;
        const next = m.rating === value ? null : value;
        try {
            const updated = await apiFetch<ChatMessage>(
                `/chat-sessions/${sessionId}/messages/${m.id}/rating`,
                { method: "PUT", body: { rating: next } }
            );
            setMessages((prev) => prev.map((x) => (x.id === updated.id ? updated : x)));
            await refreshScores(sessionId);
        } catch (err) {
            setError(err instanceof Error ? err.message : "Rating failed");
        }
    }

    // Each column is its own conversation: the shared user turns interleaved with
    // only that column's own replies. Filtering the flat list gives exactly that.
    function columnThread(label: string): ChatMessage[] {
        return messages.filter((m) => m.role === "user" || m.model_label === label);
    }

    // The ollama column renders only while one is picked; the backend adds it
    // to the fan-out via the session's compare_ollama_model.
    const columns: string[] = ollamaModel === "" ? [...BASE_COLUMNS] : [...BASE_COLUMNS, "ollama"];

    // S98: honesty about picks. `pendingSwitch` is the moment after a picker
    // move but before the next send — the transcript on screen still belongs
    // to the session's STORED picks; the next send will mint a new session.
    // The session line says so instead of letting the swap clear a visible
    // transcript without explanation.
    const currentSetup = `${modelId}|${openaiModel}|${anthropicModel}|${ollamaModel}`;
    const pendingSwitch = session !== null && sessionSetupRef.current !== currentSetup;
    const ftName = session === null ? null : models.find((m) => m.id === session.fine_tuned_model_id)?.name ?? null;

    // S98: a resumed (or legacy) row can carry a pick that is NOT in the
    // hardcoded option list — a model name retired from the picker, or an
    // Ollama model installed elsewhere. Merge it in instead of letting the
    // <select> render blank: the UI must be able to SHOW what was used even
    // when it can no longer offer it as a fresh choice.
    const openaiOptions = OPENAI_MODELS.includes(openaiModel) ? OPENAI_MODELS : [openaiModel, ...OPENAI_MODELS];
    const anthropicOptions = ANTHROPIC_MODELS.includes(anthropicModel) ? ANTHROPIC_MODELS : [anthropicModel, ...ANTHROPIC_MODELS];
    const ollamaOptions = ollamaModel !== "" && !ollamaModels.includes(ollamaModel) ? [ollamaModel, ...ollamaModels] : ollamaModels;

    return (
        <div className="compare">
            <div className="compare-head">
                <div>
                    <div className="page-eyebrow" style={{ color: "var(--primary)" }}>Agent tester</div>
                    <h1 className="page-title">Compare</h1>
                </div>
                <div className="compare-picks">
                    <select
                        className="select compare-model-select"
                        value={modelId}
                        aria-label="Fine-tuned model to test"
                        onChange={(e) => setModelId(e.target.value === "" ? "" : Number(e.target.value))}
                        required
                    >
                        <option value="">Select a fine-tuned model</option>
                        {models.map((m) => (
                            <option key={m.id} value={m.id}>
                                {m.name}
                            </option>
                        ))}
                    </select>
                    <select
                        className="select compare-model-select"
                        value={ollamaModel}
                        aria-label="Ollama model for the extra column"
                        onChange={(e) => setOllamaModel(e.target.value)}
                        title={ollamaModels.length === 0 ? "No models installed in Ollama" : "Optional fifth column"}
                    >
                        <option value="">Ollama column: off</option>
                        {ollamaOptions.map((m) => (
                            <option key={m} value={m}>Ollama: {m}</option>
                        ))}
                    </select>
                </div>
            </div>

            {/* S98: recent compares. The backend has stored every session's
                hosted picks since S13 but the UI never listed them — a reload
                orphaned the whole compare. Newest-first chips resume any of
                them: transcript, leaderboard, and the stored picks all come
                back (the picks are the ROADMAP box this row closes). */}
            {sessions.length > 0 && (
                <div className="compare-sessions" role="group" aria-label="Recent compares">
                    <span className="cs-title">Recent</span>
                    {sessions.slice(0, 8).map((s) => {
                        const name = models.find((m) => m.id === s.fine_tuned_model_id)?.name;
                        const active = session !== null && session.id === s.id;
                        return (
                            // S107: the chip is wrapped (a button cannot nest
                            // a button) so every remembered compare carries
                            // its own forget ✕ beside the resume action.
                            <span className="cs-wrap" key={s.id}>
                                <button
                                    type="button"
                                    className={`cs-chip${active ? " on" : ""}`}
                                    onClick={() => resumeSession(s)}
                                    disabled={sending || resuming}
                                    aria-pressed={active}
                                    title={name
                                        ? `Resume this compare — ${sessionPicks(s)}`
                                        : "This compare's fine-tuned model was deleted — history loads read-only"}
                                >
                                    <span className="cs-model">{name ?? "deleted model"}</span>
                                    <span className="cs-picks">{sessionPicks(s)}</span>
                                    <span className="cs-meta">{s.message_count ?? 0} msgs · {timeAgo(s.created_at)}</span>
                                </button>
                                <button
                                    type="button"
                                    className="cs-forget"
                                    onClick={() => askForget(s)}
                                    disabled={sending || resuming}
                                    aria-label={`Forget compare #${s.id}`}
                                    title="Forget this compare (transcript deleted)"
                                >
                                    <X size={11} />
                                </button>
                            </span>
                        );
                    })}
                </div>
            )}
            {forgetNote && <p className="run-explainer-fix" role="status">{forgetNote}</p>}

            {/* S98: the live session's identity line — stored picks first, and
                honest flags for the two states that used to be invisible:
                pickers diverging from the session (next send = new compare)
                and a resumed session whose model no longer exists. */}
            {session && (
                <div className="compare-session-line" role="status">
                    <span className="csl-id">Compare #{session.id}</span>
                    <span className="csl-picks">{ftName ? `${ftName} vs ` : ""}{sessionPicks(session)}</span>
                    {pendingSwitch && (
                        <span className="csl-pending">pickers changed — the next send starts a new compare</span>
                    )}
                    {/* The list is owner-scoped, so a missing name here means
                        exactly one thing: the model was deleted since. */}
                    {ftName === null && (
                        <span className="csl-gone">fine-tuned model was deleted — history is read-only</span>
                    )}
                    {resuming && <span className="csl-resume">loading…</span>}
                </div>
            )}

            {error && <p className="form-error" role="alert">{error}</p>}

            {/* S58: the run-card leaderboard. Ranks columns by persisted
                session thumbs (net first, then raw 👍 count, then label) —
                the order comes from the server, we just render it. Hidden
                until the first vote so a fresh compare stays uncluttered. */}
            {scores && scores.total_rated > 0 && (
                <div className="compare-scoreboard" role="status"
                     aria-label={`Session leaderboard, ${scores.total_rated} replies rated`}>
                    <span className="sb-title">Session score</span>
                    {scores.scores.filter((s) => s.replies > 0).map((s, i) => (
                        <span className="sb-row" key={s.label}>
                            <span className="sb-rank">{i + 1}</span>
                            <span className="col-dot" style={{ background: COL_COLOR[s.label] }} />
                            <span className="sb-name" style={{ color: COL_COLOR[s.label] }}>{COL_NAME[s.label]}</span>
                            <span className="sb-up">👍 {s.up}</span>
                            <span className="sb-down">👎 {s.down}</span>
                            <span className={`sb-net${s.net > 0 ? " pos" : s.net < 0 ? " neg" : ""}`}>
                                {s.net > 0 ? `+${s.net}` : s.net}
                            </span>
                        </span>
                    ))}
                </div>
            )}

            {/* S99: the honest context tell — the replay was trimmed, the
                transcript on screen was not. Quiet status line, not an error:
                it explains WHY a model may forget an early turn. */}
            {trimNote && (
                <p className="context-trim-note" role="status">{trimNote}</p>
            )}

            <div className={`compare-cols${columns.length === 5 ? " cols-five" : ""}`} ref={colsRef}>
                {columns.map((label) => (
                    <div className="compare-col" key={label}>
                        <div className="compare-col-head">
                            <span className="col-dot" style={{ background: COL_COLOR[label] }} />
                            <span className="col-name" style={{ color: COL_COLOR[label] }}>{COL_NAME[label]}</span>
                            {/* S58: this column's running tally in its own head. */}
                            {scores && (() => {
                                const mine = scores.scores.find((s) => s.label === label);
                                return mine && mine.rated > 0 ? (
                                    <span className="col-score" title={`${mine.up} up, ${mine.down} down of ${mine.replies} replies`}>
                                        👍{mine.up} 👎{mine.down}
                                    </span>
                                ) : null;
                            })()}
                            {label === "openai" ? (
                                <select
                                    className="select col-picker"
                                    value={openaiModel}
                                    onChange={(e) => setOpenaiModel(e.target.value)}
                                    title="OpenAI model for this column"
                                >
                                    {openaiOptions.map((m) => (
                                        <option key={m} value={m}>{m}</option>
                                    ))}
                                </select>
                            ) : label === "anthropic" ? (
                                <select
                                    className="select col-picker"
                                    value={anthropicModel}
                                    onChange={(e) => setAnthropicModel(e.target.value)}
                                    title="Anthropic model for this column"
                                >
                                    {anthropicOptions.map((m) => (
                                        <option key={m} value={m}>{m}</option>
                                    ))}
                                </select>
                            ) : label === "ollama" ? (
                                <span className="col-cat">{ollamaModel}</span>
                            ) : (
                                <span className="col-cat">{COL_CATEGORY[label]}</span>
                            )}
                        </div>
                        <div className="compare-thread">
                            {columnThread(label).map((m) =>
                                m.role === "user" ? (
                                    <div className="msg msg-user" key={m.id}>
                                        <div className="bubble bubble-user">{m.content}</div>
                                    </div>
                                ) : m.status === "error" ? (
                                    // S75: persisted failure row — the same
                                    // ⚠ bubble the live turn used to show,
                                    // but now it survives a reload.
                                    <div className="msg msg-model" key={m.id}>
                                        <div className="bubble bubble-error">⚠ {m.content}</div>
                                    </div>
                                ) : (
                                    // S58: an answered reply — thumb it. The
                                    // stack keeps the thumbs anchored under
                                    // the bubble, not beside it.
                                    <div className="msg msg-model" key={m.id}>
                                        <div className="msg-stack">
                                            <div className="bubble bubble-model">{m.content}</div>
                                            <span className="thumbs">
                                                <button
                                                    type="button"
                                                    className={`thumb-btn${m.rating === 1 ? " on-up" : ""}`}
                                                    aria-label="Good answer"
                                                    aria-pressed={m.rating === 1}
                                                    title={m.rating === 1 ? "Rated 👍 — click to clear" : "Mark this answer good"}
                                                    onClick={() => rate(m, 1)}
                                                >
                                                    <ThumbsUp size={12} />
                                                </button>
                                                <button
                                                    type="button"
                                                    className={`thumb-btn${m.rating === -1 ? " on-down" : ""}`}
                                                    aria-label="Bad answer"
                                                    aria-pressed={m.rating === -1}
                                                    title={m.rating === -1 ? "Rated 👎 — click to clear" : "Mark this answer bad"}
                                                    onClick={() => rate(m, -1)}
                                                >
                                                    <ThumbsDown size={12} />
                                                </button>
                                            </span>
                                        </div>
                                    </div>
                                )
                            )}
                            {sending && (
                                <div className="msg msg-model">
                                    {/* S18: the shared VU meter replaces the
                                        per-column pulsing dots. */}
                                    <div className="thinking" style={{ color: COL_COLOR[label] }}>
                                        <VuMeter bars={4} />
                                    </div>
                                </div>
                            )}
                        </div>
                    </div>
                ))}
            </div>

            <form className="compare-input" onSubmit={handleSend}>
                <input
                    className="input"
                    aria-label={`Message to send to all ${columns.length} compared models`}
                    placeholder={`Message all ${columns.length} models…`}
                    value={prompt}
                    onChange={(e) => setPrompt(e.target.value)}
                    required
                />
                <button type="submit" className="btn btn-primary" disabled={sending || resuming || modelId === "" || prompt.trim() === ""}>
                    <Send size={16} /> {sending ? "Asking…" : resuming ? "Loading…" : "Send"}
                </button>
            </form>

            {/* S107: the preview-gated confirm for forgetting a compare —
                opens only once the dry_run counts land (S56 discipline:
                never delete behind a vague "are you sure?"). */}
            {forgetTarget && (
                <ConfirmDialog
                    open={forgetPreview !== null}
                    title={`Forget compare #${forgetTarget.id}?`}
                    message={
                        forgetPreview
                            ? `Forgets this transcript: ${forgetPreview.messages_deleted} message${forgetPreview.messages_deleted === 1 ? "" : "s"} (including failed ⚠ rows and the S58 ratings on them). The compared models themselves stay. This cannot be undone.`
                            : "Checking how long this transcript is…"
                    }
                    confirmLabel="Forget"
                    onConfirm={confirmForget}
                    onCancel={() => { setForgetTarget(null); setForgetPreview(null); }}
                />
            )}
        </div>
    );
}
