import { useEffect, useRef, useState } from "react";
import { Check, ChevronDown, ChevronUp, Copy, Terminal } from "lucide-react";
import { apiFetch } from "../api";
import VuMeter from "./VuMeter";
import type { Modelfile } from "../types";

// The quantize list mirrors backend/training/modelfile.py KNOWN_QUANTIZATIONS
// (S62). "none" renders a Modelfile without a QUANTIZE line — the GGUF's own
// quantization is then kept. An unknown value 400s server-side with the
// accepted list; the select simply never offers one.
const QUANTIZE = [
    "none",
    "Q2_K", "Q3_K_S", "Q3_K_M", "Q3_K_L",
    "Q4_K_S", "Q4_K_M", "Q5_K_S", "Q5_K_M",
    "Q6_K", "Q8_0", "F16",
];

type Props = {
    modelId: number;
    open: boolean;
    onToggle: () => void;
};

// S106: the S62 modelfile endpoint, surfaced in the browser. Owner-only data
// by construction (the endpoint 404s for strangers; here we only ever render
// it inside the owner's own Models list). Every failure stays inside this
// panel — an optional nicety never poisons the page (S56 rule).
export default function ServePanel({ modelId, open, onToggle }: Props) {
    const [data, setData] = useState<Modelfile | null>(null);
    const [busy, setBusy] = useState(false);
    const [error, setError] = useState<string | null>(null);
    const [quantize, setQuantize] = useState("none");
    const [copied, setCopied] = useState<"file" | "cmd" | null>(null);
    // S68 lesson: a late response must never land after a newer request.
    const seqRef = useRef(0);

    useEffect(() => {
        if (!open) return;
        const seq = ++seqRef.current;
        setBusy(true);
        setError(null);
        const q = quantize !== "none" ? `?quantize=${quantize}` : "";
        apiFetch<Modelfile>(`/fine-tuned-models/${modelId}/modelfile${q}`)
            .then((out) => {
                if (seqRef.current !== seq) return;
                setData(out);
            })
            .catch((err) => {
                if (seqRef.current !== seq) return;
                setData(null);
                setError(err instanceof Error ? err.message : "Could not render the Modelfile");
            })
            .finally(() => {
                if (seqRef.current === seq) setBusy(false);
            });
    }, [open, modelId, quantize]);

    // Closing the card drops the payload so a re-open refetches (the fused
    // dir on the paired Mac may have gained its .gguf since last time).
    useEffect(() => {
        if (!open) {
            seqRef.current++;
            setData(null);
            setError(null);
            setQuantize("none");
        }
    }, [open]);

    async function copy(kind: "file" | "cmd", text: string) {
        try {
            await navigator.clipboard.writeText(text);
            setCopied(kind);
            window.setTimeout(() => setCopied((c) => (c === kind ? null : c)), 1500);
        } catch {
            // Clipboard refusal (http/insecure context) — the visible text is
            // still there to select by hand; never throw from a copy button.
        }
    }

    return (
        <div className="serve">
            <button
                type="button"
                className="btn btn-ghost btn-sm serve-toggle"
                aria-expanded={open}
                aria-controls={`serve-body-${modelId}`}
                onClick={onToggle}
            >
                <Terminal size={13} /> Serve
                {open ? <ChevronUp size={13} /> : <ChevronDown size={13} />}
            </button>

            {open && (
                <div className="serve-body" id={`serve-body-${modelId}`} role="region" aria-label="Serve this model with Ollama">
                    {busy && (
                        <p className="serve-busy">
                            <VuMeter bars={3} /> Rendering Modelfile…
                        </p>
                    )}
                    {!busy && error && <p className="form-error" role="alert">{error}</p>}
                    {!busy && !error && data && !data.has_gguf && (
                        <div className="serve-hint">
                            <p>
                                No GGUF reachable for this row yet — Ollama imports GGUF, and the
                                fused model ships as MLX safetensors today. The bytes live on the
                                Mac that trained, so convert there once, then re-open this panel:
                            </p>
                            <pre className="serve-code serve-code-plain">{data.hint}</pre>
                        </div>
                    )}
                    {!busy && !error && data && data.has_gguf && (
                        <>
                            <div className="serve-row">
                                <label className="label serve-quant-label" htmlFor={`serve-q-${modelId}`}>
                                    Import-time quantize
                                </label>
                                <select
                                    id={`serve-q-${modelId}`}
                                    className="input serve-quant"
                                    value={quantize}
                                    onChange={(e) => setQuantize(e.target.value)}
                                >
                                    {QUANTIZE.map((q) => (
                                        <option key={q} value={q}>{q}</option>
                                    ))}
                                </select>
                                <span className="serve-tag">tag <b>{data.ollama_tag}</b></span>
                            </div>
                            <div className="serve-file-head">
                                <span className="serve-file-name">Modelfile</span>
                                <button
                                    type="button"
                                    className="btn btn-ghost btn-sm"
                                    onClick={() => copy("file", data.modelfile ?? "")}
                                    aria-label="Copy Modelfile text"
                                >
                                    {copied === "file" ? <Check size={13} /> : <Copy size={13} />}{" "}
                                    {copied === "file" ? "Copied" : "Copy"}
                                </button>
                            </div>
                            <pre className="serve-code">{data.modelfile}</pre>
                            {data.create_command && (
                                <div className="serve-cmd">
                                    <code>{data.create_command}</code>
                                    <button
                                        type="button"
                                        className="btn btn-ghost btn-sm"
                                        onClick={() => copy("cmd", data.create_command ?? "")}
                                        aria-label="Copy create command"
                                    >
                                        {copied === "cmd" ? <Check size={13} /> : <Copy size={13} />}{" "}
                                        {copied === "cmd" ? "Copied" : "Copy"}
                                    </button>
                                </div>
                            )}
                            <p className="serve-foot">
                                Run it on the machine that holds <code>{data.source}</code> — the
                                weights never left it (S26). Same thing end to end from that
                                Mac's terminal: <code>llmtuner serve --latest --create</code>.
                            </p>
                        </>
                    )}
                </div>
            )}
        </div>
    );
}
