import { useEffect, useState } from "react";
import { HelpCircle } from "lucide-react";
import { apiFetch } from "../api";
import type { ErrorExplanation, ExplainLlmResult } from "../types";

// S112 (rule-3 self-draft): the S29/S96 failure explainer, extracted from
// Train's live run card into ONE shared component — the S51 LossChart no-drift
// lesson (Train + History render the same curve; two inlined copies of
// "What this probably means" is how drift bugs are born). The endpoints have
// been run-id keyed and owner-scoped since they shipped, yet the only reader
// was the live card: a run that failed in an earlier session showed its raw
// traceback in History and never its explanation.
//
// Contract carried over verbatim from S29/S96:
// - rules (GET /explain) are free, offline, and fetched as soon as an
//   explainer-eligible run is in view; fetch failures stay SILENT — the raw
//   error box on the card already shows the truth, the explainer is a courtesy;
// - the ONLY path that spends a hosted LLM call is the explicit "Ask AI"
//   click (POST /explain-llm); busy state guards double-clicks, a failed
//   fetch keeps the rules visible, and the merged answer never rides a stale
//   run — every reset keys on runId, the same rule S96 enforced on `run`.
//
// runId = null means "nothing to explain" (not failed / no persisted error
// text) and blanks the whole surface.

type Props = { runId: number | null };

export default function RunExplainer({ runId }: Props) {
    const [explains, setExplains] = useState<ErrorExplanation[]>([]);
    // S96: merged rules+AI reading, fetched only on the explicit "Ask AI"
    // click. null = never asked for this run.
    const [aiExplain, setAiExplain] = useState<ExplainLlmResult | null>(null);
    const [aiBusy, setAiBusy] = useState(false);

    useEffect(() => {
        setAiExplain(null);
        setAiBusy(false);
        if (runId === null) {
            setExplains([]);
            return;
        }
        apiFetch<ErrorExplanation[]>(`/training-runs/${runId}/explain`)
            .then(setExplains)
            .catch(() => setExplains([]));
    }, [runId]);

    function askAi() {
        if (runId === null || aiBusy) return;
        setAiBusy(true);
        apiFetch<ExplainLlmResult>(`/training-runs/${runId}/explain-llm`, { method: "POST" })
            .then(setAiExplain)
            .catch((e) =>
                setAiExplain({ entries: [], llm_used: false, cached: false, error: String(e) })
            )
            .finally(() => setAiBusy(false));
    }

    if (runId === null) return null;
    if (explains.length === 0 && !aiExplain) return null;

    return (
        <div className="run-explainer" role="note">
            <div className="run-explainer-heading">
                What this probably means
                {/* S96: honesty chip — the merged answer only
                    exists because the user asked for it. */}
                <span className="hint" tabIndex={0} aria-label="About the failure explainer">
                    <HelpCircle size={13} />
                    <span className="hint-bubble">
                        Cards without a badge come from our built-in map of known
                        failure patterns. "Ask AI" sends the tail of this run&rsquo;s
                        error log (secrets redacted) to the configured model and
                        adds its reading below, labelled AI. Nothing else about the
                        run leaves the server, and a cached answer never re-bills.
                    </span>
                </span>
            </div>
            {/* S96: before the first Ask AI click the plain
                rule list renders; after it, the server's
                merged list (rules first, AI after, generic
                fallback dropped when the model answered). */}
            {(aiExplain ? aiExplain.entries : explains.map((ex) => ({ ...ex, source: "rule" as const }))).map(
                (ex, i) => (
                    <div className="run-explainer-item" key={`${ex.source}-${i}-${ex.title}`}>
                        <strong>{ex.title || "Notes from the error"}</strong>
                        {ex.source === "llm" && <span className="ai-badge">AI</span>}
                        <p>{ex.cause}</p>
                        <p className="run-explainer-fix">{ex.fix}</p>
                    </div>
                )
            )}
            {aiExplain && !aiExplain.llm_used && aiExplain.error && (
                <p className="run-explainer-fix">{aiExplain.error}</p>
            )}
            <div className="explain-ai-row">
                <button
                    type="button"
                    className="btn btn-ghost btn-sm"
                    onClick={askAi}
                    disabled={aiBusy}
                >
                    {aiBusy ? "Thinking…" : aiExplain ? (aiExplain.llm_used ? "Re-ask AI" : "Try AI again") : "Ask AI about this failure"}
                </button>
                {aiExplain?.cached && (
                    <span className="run-meta">cached answer (no new API call)</span>
                )}
            </div>
        </div>
    );
}
