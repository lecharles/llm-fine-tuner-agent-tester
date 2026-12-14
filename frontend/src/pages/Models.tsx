import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Box, Trash2 } from "lucide-react";
import { apiFetch } from "../api";
import { displayStatus } from "../statusText";
import ShareToggle, { type Visibility } from "../components/ShareToggle";
import ServePanel from "../components/ServePanel";
import ConfirmDialog from "../components/ConfirmDialog";
import VuMeter from "../components/VuMeter";
import EmptyState from "../components/EmptyState";
import type { FineTunedModel, PruneResult } from "../types";

// S107: confirm copy from the server's dry_run counts (S56 discipline), plus
// the S26 honesty line — forgetting the record does not touch the weights
// that never left the machine that trained them.
function forgetMessage(m: FineTunedModel, p: PruneResult): string {
    const parts = [`Forgets “${m.name}” from your models and the library.`];
    if (p.sessions_deleted > 0) {
        parts.push(`Also prunes ${p.sessions_deleted} compare session${p.sessions_deleted === 1 ? "" : "s"} (${p.messages_deleted} message${p.messages_deleted === 1 ? "" : "s"}) that used it.`);
    }
    parts.push(`Run #${m.training_run_id} stays in your history.`);
    parts.push("The model files themselves live on the machine that trained them — this only forgets the record here.");
    parts.push("This cannot be undone.");
    return parts.join(" ");
}

// Model status -> badge color (a model lands "ready" once it is fused).
const STATUS_CLASS: Record<string, string> = {
    ready: "badge-success",
    completed: "badge-success",
    fused: "badge-success",
};

// Models: the user's fused fine-tuned models. The list itself is read-only,
// but S32 adds the one owner-side mutation: the public/private share toggle.
export default function Models() {
    const [models, setModels] = useState<FineTunedModel[]>([]);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState<string | null>(null);
    // S106: one serve panel open at a time — these are long text blocks, and
    // a gallery of half-read Modelfiles helps nobody.
    const [serveId, setServeId] = useState<number | null>(null);
    // S107: forget-a-record flow (dry_run preview → confirm → remove card).
    const [forgetTarget, setForgetTarget] = useState<FineTunedModel | null>(null);
    const [forgetPreview, setForgetPreview] = useState<PruneResult | null>(null);
    const [forgetNote, setForgetNote] = useState<string | null>(null);

    async function askForget(m: FineTunedModel) {
        setForgetTarget(m);
        setForgetPreview(null);
        try {
            setForgetPreview(await apiFetch<PruneResult>(`/fine-tuned-models/${m.id}?dry_run=true`, { method: "DELETE" }));
        } catch (e) {
            setForgetTarget(null);
            setError(e instanceof Error ? e.message : "Failed to check dependencies");
        }
    }

    async function confirmForget() {
        if (!forgetTarget) return;
        const id = forgetTarget.id;
        const name = forgetTarget.name;
        try {
            const p = await apiFetch<PruneResult>(`/fine-tuned-models/${id}`, { method: "DELETE" });
            setModels((prev) => prev.filter((x) => x.id !== id));
            if (serveId === id) setServeId(null);
            setForgetNote(
                `Forgot “${name}”${p.sessions_deleted > 0 ? ` and ${p.sessions_deleted} compare session${p.sessions_deleted === 1 ? "" : "s"} built on it` : ""}. The weights on the machine that trained it are untouched.`
            );
        } catch (e) {
            setError(e instanceof Error ? e.message : "Failed to delete model");
        } finally {
            setForgetTarget(null);
            setForgetPreview(null);
        }
    }

    useEffect(() => {
        apiFetch<FineTunedModel[]>("/fine-tuned-models")
            .then(setModels)
            .catch((err) => setError(err instanceof Error ? err.message : "Failed to load models"))
            .finally(() => setLoading(false));
    }, []);

    return (
        <div className="page">
            <div className="page-eyebrow" style={{ color: "var(--success)" }}>Fine-tuned</div>
            <h1 className="page-title">Models</h1>
            {!loading && !error && models.length > 0 && (
                <div className="page-sub">
                    {models.length} model{models.length !== 1 ? "s" : ""} from your training runs.
                </div>
            )}

            {loading && (
                <p className="loading">
                    <VuMeter bars={4} /> Loading…
                </p>
            )}
            {error && <p className="form-error" role="alert">{error}</p>}
            {forgetNote && <p className="run-explainer-fix" role="status">{forgetNote}</p>}
            {!loading && !error && models.length === 0 && (
                <EmptyState
                    icon={Box}
                    tint="success"
                    title="No fine-tuned models yet"
                    hint="Finish a training run and its fused model lands here, ready to compare."
                    action={
                        <Link className="btn btn-primary" to="/train">
                            Go to Train
                        </Link>
                    }
                />
            )}

            {!loading && !error && models.length > 0 && (
                <div className="models-list">
                    {models.map((m) => (
                        <div className="card" key={m.id}>
                            <div className="model-head">
                                <div className="model-id">
                                    <span className="model-icon">
                                        <Box size={18} />
                                    </span>
                                    <div>
                                        <div className="model-name">{m.name}</div>
                                        <div className="model-sub">from run #{m.training_run_id}</div>
                                    </div>
                                </div>
                                <div className="model-actions">
                                    <ShareToggle
                                        kind="model"
                                        id={m.id}
                                        visibility={m.visibility}
                                        name={m.name}
                                        onToggled={(v: Visibility) =>
                                            setModels((prev) => prev.map((x) => (x.id === m.id ? { ...x, visibility: v } : x)))
                                        }
                                        onError={(msg) => setError(msg)}
                                    />
                                    {/* S107: forget this record (dry_run preview
                                        first — compare sessions cascade with it). */}
                                    <button
                                        className="btn-icon btn-icon-danger"
                                        onClick={() => askForget(m)}
                                        aria-label={`Forget model ${m.name}`}
                                        title="Forget this model record"
                                    >
                                        <Trash2 size={14} />
                                    </button>
                                    <span className={`badge ${STATUS_CLASS[m.status] ?? "badge-neutral"}`}>
                                        {displayStatus(m.status)}
                                    </span>
                                </div>
                            </div>
                            <div className="model-meta">
                                <span>base <b>{m.base_model}</b></span>
                                {m.size_mb !== null && <span>size <b>{m.size_mb} MB</b></span>}
                                {m.format && <span>format <b>{m.format}</b></span>}
                                <span>created <b>{new Date(m.created_at).toLocaleDateString(undefined, { month: "short", day: "numeric" })}</b></span>
                            </div>
                            {/* S106: the serve card — S62 modelfile + ollama create command */}
                            <ServePanel
                                modelId={m.id}
                                open={serveId === m.id}
                                onToggle={() => setServeId(serveId === m.id ? null : m.id)}
                            />
                        </div>
                    ))}
                </div>
            )}

            {/* S107: the preview-gated confirm for forgetting a model. */}
            {forgetTarget && (
                <ConfirmDialog
                    open={forgetPreview !== null}
                    title={`Forget “${forgetTarget.name}”?`}
                    message={forgetPreview ? forgetMessage(forgetTarget, forgetPreview) : "Checking which compares used it…"}
                    confirmLabel="Forget"
                    onConfirm={confirmForget}
                    onCancel={() => { setForgetTarget(null); setForgetPreview(null); }}
                />
            )}
        </div>
    );
}