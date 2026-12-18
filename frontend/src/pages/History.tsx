import { useEffect, useState } from "react";
import type { ReactNode } from "react";
import { Link } from "react-router-dom";
import { History as HistoryIcon, HelpCircle, Trash2, X } from "lucide-react";
import { apiFetch } from "../api";
import { displayStatus } from "../statusText";
import LossChart from "../components/LossChart";
import RunExplainer from "../components/RunExplainer";
import VuMeter from "../components/VuMeter";
import EmptyState from "../components/EmptyState";
import ConfirmDialog from "../components/ConfirmDialog";
import type { LossPoint, PruneResult, TrainingRun, TrainingRunHistory } from "../types";

// S36 (#36): run history 2 — the history page. The list comes from the S35
// endpoint GET /api/training-runs/history (dataset, base model, iters, final
// loss); selecting a row replays that run's loss curve via GET /losses (the
// same tolerant train.log parser the live Train chart uses) and opens the log
// viewer for whatever the backend persisted on the run (#42: error text +
// train.log tail + fuse.log tail on failures).

const STATUS_CLASS: Record<string, string> = {
    queued: "badge-neutral",
    running: "badge-warning",
    completed: "badge-success",
    failed: "badge-danger",
};

const fmtLoss = (v: number | null) => (v == null ? "—" : v.toFixed(4));
const shortModel = (m: string) => m.split("/").pop() ?? m;
const fmtDate = (iso: string) =>
    new Date(iso).toLocaleDateString(undefined, { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" });

// S107: the confirm copy is built from the server's dry_run counts (S56
// discipline: preview every cascade with the exact numbers the commit will
// report — never delete behind a vague "are you sure?").
function pruneMessage(p: PruneResult): ReactNode {
    const parts: string[] = [
        `Forgets run #${p.id}'s record. Your datasets stay.`,
    ];
    if (p.models_deleted > 0 || p.sessions_deleted > 0) {
        const chain = [];
        if (p.models_deleted > 0) chain.push(`${p.models_deleted} fused model record${p.models_deleted === 1 ? "" : "s"} it produced`);
        if (p.sessions_deleted > 0) chain.push(`${p.sessions_deleted} compare session${p.sessions_deleted === 1 ? "" : "s"} (${p.messages_deleted} message${p.messages_deleted === 1 ? "" : "s"})`);
        parts.push(`Also prunes: ${chain.join(" and ")}.`);
    }
    if (p.workspace === "present") {
        parts.push("This machine still holds the run's training folder (data, adapters, log) — it is deleted with the run.");
    } else if (p.workspace === "absent") {
        parts.push("No training folder for it exists on this machine.");
    }
    parts.push("This cannot be undone.");
    return parts.join(" ");
}

export default function History() {
    const [rows, setRows] = useState<TrainingRunHistory[]>([]);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState<string | null>(null);

    // S107: prune flow state — target row, dry_run preview once it lands,
    // and an honest post-delete status line.
    const [pruneTarget, setPruneTarget] = useState<TrainingRunHistory | null>(null);
    const [prunePreview, setPrunePreview] = useState<PruneResult | null>(null);
    const [pruneNote, setPruneNote] = useState<string | null>(null);

    async function askPrune(run: TrainingRunHistory) {
        setPruneTarget(run);
        setPrunePreview(null);
        try {
            const p = await apiFetch<PruneResult>(`/training-runs/${run.id}?dry_run=true`, { method: "DELETE" });
            setPrunePreview(p);
        } catch (e) {
            // 409 (active run) and friends surface verbatim, inline (S56:
            // an optional nicety never poisons the page beyond itself).
            setPruneTarget(null);
            setError((e as Error).message);
        }
    }

    async function confirmPrune() {
        if (!pruneTarget) return;
        const id = pruneTarget.id;
        try {
            const p = await apiFetch<PruneResult>(`/training-runs/${id}`, { method: "DELETE" });
            setRows((prev) => prev.filter((r) => r.id !== id));
            if (selectedId === id) {
                setSelectedId(null);
                setDetail(null);
                setLosses([]);
            }
            const extras = [
                p.models_deleted > 0 ? `${p.models_deleted} model record${p.models_deleted === 1 ? "" : "s"}` : "",
                p.sessions_deleted > 0 ? `${p.sessions_deleted} compare session${p.sessions_deleted === 1 ? "" : "s"}` : "",
                p.workspace === "removed" ? "training folder" : "",
            ].filter(Boolean);
            setPruneNote(
                `Run #${id} pruned${extras.length ? ` — with ${extras.join(", ")} — ` : " — "}${p.messages_deleted} transcript message${p.messages_deleted === 1 ? "" : "s"} removed.`
            );
        } catch (e) {
            setError((e as Error).message);
        } finally {
            setPruneTarget(null);
            setPrunePreview(null);
        }
    }

    const [selectedId, setSelectedId] = useState<number | null>(null);
    const [detail, setDetail] = useState<TrainingRun | null>(null);
    const [losses, setLosses] = useState<LossPoint[]>([]);
    const [detailLoading, setDetailLoading] = useState(false);
    const [detailError, setDetailError] = useState<string | null>(null);

    useEffect(() => {
        let alive = true;
        apiFetch<TrainingRunHistory[]>("/training-runs/history")
            .then((data) => { if (alive) setRows(data); })
            .catch((e: Error) => { if (alive) setError(e.message); })
            .finally(() => { if (alive) setLoading(false); });
        return () => { alive = false; };
    }, []);

    async function openDetail(run: TrainingRunHistory) {
        setSelectedId(run.id);
        setDetail(null);
        setLosses([]);
        setDetailError(null);
        setDetailLoading(true);
        try {
            // Run row (carries the persisted failure text) + its loss points,
            // fetched together — the curve is the log replay, the text is the
            // log the backend kept.
            const [runRow, points] = await Promise.all([
                apiFetch<TrainingRun>(`/training-runs/${run.id}`),
                apiFetch<LossPoint[]>(`/training-runs/${run.id}/losses`),
            ]);
            setDetail(runRow);
            setLosses(points);
        } catch (e) {
            setDetailError((e as Error).message);
        } finally {
            setDetailLoading(false);
        }
    }

    const selected = rows.find((r) => r.id === selectedId) ?? null;

    return (
        <div className="page">
            <div className="page-eyebrow" style={{ color: "var(--info)" }}>Training</div>
            <h1 className="page-title">Run history</h1>
            <div className="page-sub">Every training run you started, newest first. Pick a run to replay its loss curve and read the log.</div>

            {error && <p className="form-error" role="alert">{error}</p>}
            {pruneNote && <p className="run-explainer-fix" role="status">{pruneNote}</p>}
            {loading && (
                <p className="hist-loading">Loading runs&hellip; <VuMeter bars={4} /></p>
            )}
            {!loading && !error && rows.length === 0 && (
                <EmptyState
                    icon={HistoryIcon}
                    tint="info"
                    title="No training runs yet"
                    hint="Every run you start lands here — pick one later to replay its loss curve and read the log."
                    action={
                        <Link className="btn btn-primary" to="/train">
                            Start a run
                        </Link>
                    }
                />
            )}

            {!loading && !error && rows.length > 0 && (
                <div className="table">
                    <div className="table-head">
                        <div className="cell hist-cell-run">Run</div>
                        <div className="cell cell-grow">Dataset</div>
                        <div className="cell hist-cell-model">Base model</div>
                        <div className="cell hist-cell-num">Iters</div>
                        <div className="cell hist-cell-num">
                            Final loss
                            {/* S65 (#38): contextual help, reusing the S30 hint pattern. */}
                            <span className="hint" tabIndex={0} aria-label="About final loss">
                                <HelpCircle size={13} />
                                <span className="hint-bubble">
                                    The last loss the run recorded — lower means the model predicted the answers
                                    better. Compare runs only over the same dataset; different data means a
                                    different loss floor.
                                </span>
                            </span>
                        </div>
                        <div className="cell hist-cell-status">
                            Status
                            {/* S65 (#38): contextual help, reusing the S30 hint pattern. */}
                            <span className="hint" tabIndex={0} aria-label="About run status">
                                <HelpCircle size={13} />
                                <span className="hint-bubble">
                                    Runs serialize per user: while one of your runs is queued or running, a
                                    second start is refused until it finishes. A queued run carries its
                                    place in line — the Train page shows it, and the refusal card can
                                    walk you to the run in the way.
                                </span>
                            </span>
                        </div>
                        <div className="cell cell-date">Created</div>
                        <div className="cell cell-actions" />
                    </div>
                    {rows.map((r) => (
                        <div
                            className={`table-row hist-row${r.id === selectedId ? " hist-row-active" : ""}`}
                            key={r.id}
                            onClick={() => openDetail(r)}
                        >
                            <div className="cell hist-cell-run">#{r.id}</div>
                            <div className="cell cell-grow">{r.dataset_name}</div>
                            <div className="cell hist-cell-model" title={r.base_model}>{shortModel(r.base_model)}</div>
                            <div className="cell hist-cell-num">{r.iters}</div>
                            <div className="cell hist-cell-num">{fmtLoss(r.final_loss)}</div>
                            <div className="cell hist-cell-status">
                                <span className={`badge ${STATUS_CLASS[r.status] ?? "badge-neutral"}`}>
                                    {r.status === "running" && <span className="pulse-dot" />}
                                    {displayStatus(r.status)}
                                </span>
                            </div>
                            <div className="cell cell-date">{fmtDate(r.created_at)}</div>
                            <div className="cell cell-actions">
                                <button
                                    className="btn-icon"
                                    onClick={(e) => { e.stopPropagation(); openDetail(r); }}
                                    aria-label={`View run #${r.id} log and loss replay`}
                                >
                                    <span className="hist-view-label">View</span>
                                </button>
                                {/* S107: only terminal runs prune — the row is
                                    a shelf entry once the run has ended. */}
                                {(r.status === "completed" || r.status === "failed") && (
                                    <button
                                        className="btn-icon hist-prune"
                                        onClick={(e) => { e.stopPropagation(); askPrune(r); }}
                                        aria-label={`Prune run #${r.id} and what it produced`}
                                        title="Prune this run's record"
                                    >
                                        <Trash2 size={14} />
                                    </button>
                                )}
                            </div>
                        </div>
                    ))}
                </div>
            )}

            {selected && (
                <div className="card hist-detail" aria-live="polite">
                    <div className="run-head">
                        <span className="run-id">Run #{selected.id}</span>
                        <span className={`badge ${STATUS_CLASS[selected.status] ?? "badge-neutral"}`}>
                            {displayStatus(selected.status)}
                        </span>
                        {/* S109: the list row comes from the frozen S35
                            /history shape; the full run (detail, fetched from
                            GET /{id}) carries S59's position — surface it. */}
                        {detail && detail.status === "queued" && detail.queue_position != null && (
                            <span className="queue-chip" title="Place in line across all active runs — runs serialize, one at a time">
                                in line · #{detail.queue_position}
                            </span>
                        )}
                        <button className="btn-icon hist-close" onClick={() => setSelectedId(null)} aria-label="Close run details">
                            <X size={15} />
                        </button>
                    </div>
                    <div className="run-meta">
                        {selected.dataset_name} · {selected.base_model} · {selected.method} · {selected.iters} iters
                        {" · final loss "}{fmtLoss(selected.final_loss)}
                        {selected.completed_at && <> · finished {fmtDate(selected.completed_at)}</>}
                    </div>

                    {detailLoading && (
                        <p className="hist-loading">Loading log &amp; curve&hellip; <VuMeter bars={4} /></p>
                    )}
                    {detailError && <p className="form-error" role="alert">{detailError}</p>}

                    {!detailLoading && !detailError && (
                        <>
                            <div className="hist-section-title">
                                Loss replay
                                {/* S65 (#38): contextual help, reusing the S30 hint pattern. */}
                                <span className="hint" tabIndex={0} aria-label="About loss replay">
                                    <HelpCircle size={13} />
                                    <span className="hint-bubble">
                                        The curve is re-read from the run&rsquo;s saved train.log, not stored in the
                                        database — hover any point for its iteration and loss (and note the axis
                                        tips from S51).
                                    </span>
                                </span>
                            </div>
                            <LossChart points={losses} iters={selected.iters} />
                            {losses.length > 0 && (
                                <div className="run-meta">{losses.length} loss point{losses.length === 1 ? "" : "s"} replayed from train.log</div>
                            )}

                            <div className="hist-section-title">Log</div>
                            {detail?.error_message ? (
                                <>
                                    <pre className="run-error">{detail.error_message}</pre>
                                    {/* S112: the explainer History never had.
                                        The run card on Train explains itself
                                        live; a run that failed in an earlier
                                        session used to be raw traceback only.
                                        Same shared RunExplainer, same two
                                        run-id-keyed owner-scoped endpoints —
                                        no second copy, no backend diff. */}
                                    <RunExplainer
                                        runId={selected.status === "failed" ? selected.id : null}
                                    />
                                </>
                            ) : (
                                <div className="hist-log-note">
                                    No log text was persisted for this run — the backend stores error text and the
                                    train.log tail when a run <em>fails</em> (#42). A finished run&rsquo;s raw train.log
                                    stays in its workspace on the machine that trained it; the loss replay above is
                                    parsed from it while the file exists.
                                </div>
                            )}
                        </>
                    )}
                </div>
            )}

            {/* S107: the preview-gated confirm — the dialog opens only once
                the server's dry_run numbers land, so the cascade is always
                shown with its exact counts. */}
            {pruneTarget && (
                <ConfirmDialog
                    open={prunePreview !== null}
                    title={`Prune run #${pruneTarget.id}?`}
                    message={prunePreview ? pruneMessage(prunePreview) : "Checking what depends on this run…"}
                    confirmLabel="Prune"
                    onConfirm={confirmPrune}
                    onCancel={() => { setPruneTarget(null); setPrunePreview(null); }}
                />
            )}
        </div>
    );
}
