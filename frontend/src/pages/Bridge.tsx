import { useEffect, useRef, useState } from "react";
import {
    Cable, Copy, HelpCircle, ShieldAlert, ShieldCheck, Plug, RefreshCw,
    Boxes, ChevronDown, ChevronRight, History, Trash2, GitMerge, Download,
    FileText,
} from "lucide-react";
import { apiFetch } from "../api";
import type {
    BridgeJobSlim, BridgePermission, BridgePermissionCreated,
    BridgeProbeResult, BridgeTrainJob, BridgeJobAck, DeviceArtifact,
} from "../types";
import ConfirmDialog from "../components/ConfirmDialog";
import LossChart from "../components/LossChart";
import VuMeter from "../components/VuMeter";
import EmptyState from "../components/EmptyState";

// S25 (issue #28) — the opt-in bridge. The web shell is the consent surface:
// a Mac can only ever touch this account's hardware through one of these
// grants, each scoped to the job kinds ticked here and revocable in one
// click. Nothing here runs on the Mac by itself; the companion dials in
// with a token that only ever appears once, on this page.

const SCOPES: { kind: string; label: string; blurb: string }[] = [
    { kind: "status", label: "status", blurb: "read-only device snapshot (safe)" },
    { kind: "train", label: "train", blurb: "run fine-tunes on this Mac" },
    { kind: "fuse", label: "fuse", blurb: "merge adapters into a model" },
    { kind: "export", label: "export", blurb: "convert/export the fused model" },
    { kind: "serve", label: "serve", blurb: "pull + serve models via Ollama" },
];

function hubUrl(): string {
    const proto = window.location.protocol === "https:" ? "wss" : "ws";
    return `${proto}://${window.location.host}/companion/ws`;
}

// S49: the CLI wants the plain https base; it derives /companion/ws itself.
function hubBase(): string {
    return `${window.location.protocol}//${window.location.host}`;
}

function fmtSeen(iso: string | null): string {
    if (!iso) return "never";
    const t = new Date(iso).getTime();
    const mins = Math.max(0, Math.round((Date.now() - t) / 60000));
    if (mins < 1) return "just now";
    if (mins < 60) return `${mins} min ago`;
    return new Date(iso).toLocaleString();
}

// S110: job started_at is a unix float from the hub, not an ISO string.
function fmtAgo(ts: number): string {
    const mins = Math.max(0, Math.round((Date.now() / 1000 - ts) / 60));
    if (mins < 1) return "just now";
    if (mins < 60) return `${mins} min ago`;
    const hrs = Math.round(mins / 60);
    if (hrs < 24) return `${hrs} h ago`;
    return new Date(ts * 1000).toLocaleDateString();
}

function fmtBytes(n: number | null): string {
    if (n === null || n === undefined) return "?";
    if (n < 1024) return `${n} B`;
    const units = ["KiB", "MiB", "GiB", "TiB"];
    let v = n / 1024;
    let i = 0;
    while (v >= 1024 && i < units.length - 1) { v /= 1024; i += 1; }
    return `${v >= 100 ? Math.round(v) : v.toFixed(1)} ${units[i]}`;
}

const JOB_ACTIVE = (s: string) => s === "sent" || s === "awaiting_result";

export default function Bridge() {
    const [perms, setPerms] = useState<BridgePermission[]>([]);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState<string | null>(null);

    // New-permission form.
    const [name, setName] = useState("");
    const [scopes, setScopes] = useState<string[]>(["status", "train"]);
    const [busy, setBusy] = useState(false);
    const [created, setCreated] = useState<BridgePermissionCreated | null>(null);
    const [copied, setCopied] = useState(false);
    const [cmdCopied, setCmdCopied] = useState(false);

    // Per-row actions.
    const [probing, setProbing] = useState<number | null>(null);
    const [probeOut, setProbeOut] = useState<Record<number, BridgeProbeResult>>({});
    const [revokeTarget, setRevokeTarget] = useState<BridgePermission | null>(null);

    // S110: the bridge, with memory. S50's job table + S26's artifact
    // pointers — shipped for weeks with zero UI readers; a page reload used
    // to orphan a running Mac job exactly like S98's compares were orphaned.
    const [jobs, setJobs] = useState<BridgeJobSlim[]>([]);
    const [artifacts, setArtifacts] = useState<DeviceArtifact[]>([]);
    const [openJob, setOpenJob] = useState<string | null>(null);
    const [jobDetail, setJobDetail] = useState<BridgeTrainJob | null>(null);
    const [forgetTarget, setForgetTarget] = useState<DeviceArtifact | null>(null);
    const [forgetBusy, setForgetBusy] = useState(false);
    // Generation guard (S68 lesson): a slow detail fetch must never land
    // after the user opened a different job (or closed this one).
    const jobSeqRef = useRef(0);

    // S113: the fuse + serve handoffs — dispatch state. A handoff is a POST
    // that returns a job id; the busy key keeps one dispatch in flight per
    // door (per-run for fuse, per-permission for pull).
    const [fuseBusy, setFuseBusy] = useState<string | null>(null);
    const [pullInputs, setPullInputs] = useState<Record<number, string>>({});
    const [pullBusy, setPullBusy] = useState<number | null>(null);

    const canFuse = (permId: number): boolean => {
        const p = perms.find((x) => x.id === permId);
        return !!p && p.status === "active"
            && (p.scopes.includes("fuse") || p.scopes.includes("export"));
    };

    async function reload() {
        try {
            setPerms(await apiFetch<BridgePermission[]>("/bridge/permissions"));
            setError(null);
        } catch (err) {
            setError(err instanceof Error ? err.message : "Failed to load bridge permissions");
        } finally {
            setLoading(false);
        }
        // Secondary sections fail quietly into empty state — an unavailable
        // history never poisons the consent page (S56 rule).
        try {
            setJobs(await apiFetch<BridgeJobSlim[]>("/bridge/jobs"));
        } catch {
            setJobs([]);
        }
        try {
            setArtifacts(await apiFetch<DeviceArtifact[]>("/bridge/artifacts"));
        } catch {
            setArtifacts([]);
        }
    }

    function fetchJobDetail(jobId: string) {
        const seq = ++jobSeqRef.current;
        apiFetch<BridgeTrainJob>(`/bridge/jobs/${jobId}`)
            .then((job) => {
                if (jobSeqRef.current === seq) setJobDetail(job);
            })
            .catch(() => {
                // Gone (hub restart) or transient: fold the card back shut.
                if (jobSeqRef.current === seq) {
                    setOpenJob(null);
                    setJobDetail(null);
                }
            });
    }

    function toggleJob(jobId: string) {
        if (openJob === jobId) {
            jobSeqRef.current += 1; // orphan any in-flight detail
            setOpenJob(null);
            setJobDetail(null);
            return;
        }
        setOpenJob(jobId);
        setJobDetail(null);
        fetchJobDetail(jobId);
    }

    useEffect(() => {
        void reload();
        // Online state changes as companions dial in/out, and S50 job records
        // stream while running: one slow heartbeat carries all three reads.
        const tick = setInterval(() => void reload(), 15000);
        return () => clearInterval(tick);
        // eslint-disable-next-line react-hooks/exhaustive-deps
    }, []);

    // S110: an OPEN job card needs a faster pulse than the page heartbeat —
    // the Train page's live card polls at 4 s for the same reason.
    useEffect(() => {
        if (!openJob) return;
        const job = jobs.find((j) => j.job_id === openJob);
        if (!job || !JOB_ACTIVE(job.status)) return; // terminal: one fetch is enough
        const id = window.setInterval(() => fetchJobDetail(openJob), 4000);
        return () => clearInterval(id);
        // eslint-disable-next-line react-hooks/exhaustive-deps
    }, [openJob, jobs]);

    // S113: dispatch a fuse job (device-local run id) and open its card in
    // the recent-jobs list — the same live view a train handoff rides. The
    // companion's fuse result (and its S110 artifact report) make the
    // pointer ledger self-heal: adapter row → fuse → fused row appears.
    async function doFuse(permId: number, runId: number) {
        const key = `${permId}:${runId}`;
        setFuseBusy(key);
        setError(null);
        try {
            const ack = await apiFetch<BridgeJobAck>(
                `/bridge/permissions/${permId}/fuse`,
                { method: "POST", body: { run_id: runId } },
            );
            await reload();
            jobSeqRef.current += 1;
            setOpenJob(ack.job_id);
            setJobDetail(null);
            fetchJobDetail(ack.job_id);
            // The new card can sit below the fold of the jobs list.
            document.getElementById(`jobs-card`)?.scrollIntoView({ behavior: "smooth", block: "start" });
        } catch (err) {
            setError(err instanceof Error ? err.message : "Could not dispatch the fuse job");
        } finally {
            setFuseBusy(null);
        }
    }

    // S113: pull a base model into the Mac's Ollama (serve scope). Progress
    // streams as job events; the result carries {model, installed}.
    async function doPull(perm: BridgePermission) {
        const model = (pullInputs[perm.id] ?? "").trim();
        if (!model) {
            setError("Type an Ollama model tag first, e.g. llama3.2:1b");
            return;
        }
        setPullBusy(perm.id);
        setError(null);
        try {
            const ack = await apiFetch<BridgeJobAck>(
                `/bridge/permissions/${perm.id}/serve`,
                { method: "POST", body: { model } },
            );
            setPullInputs((cur) => ({ ...cur, [perm.id]: "" }));
            await reload();
            jobSeqRef.current += 1;
            setOpenJob(ack.job_id);
            setJobDetail(null);
            fetchJobDetail(ack.job_id);
        } catch (err) {
            setError(err instanceof Error ? err.message : "Could not dispatch the pull job");
        } finally {
            setPullBusy(null);
        }
    }

    async function doForget() {
        const a = forgetTarget;
        setForgetTarget(null);
        if (!a) return;
        setForgetBusy(true);
        try {
            await apiFetch(`/bridge/artifacts/${a.id}`, { method: "DELETE" });
            await reload();
        } catch (err) {
            setError(err instanceof Error ? err.message : "Could not forget the pointer");
        } finally {
            setForgetBusy(false);
        }
    }

    function toggleScope(kind: string) {
        setScopes((cur) => (cur.includes(kind) ? cur.filter((s) => s !== kind) : [...cur, kind]));
    }

    async function createPermission(e: React.FormEvent) {
        e.preventDefault();
        if (!name.trim() || scopes.length === 0) return;
        setBusy(true);
        try {
            const out = await apiFetch<BridgePermissionCreated>("/bridge/permissions", {
                method: "POST",
                body: { name: name.trim(), scopes },
            });
            setCreated(out);
            setName("");
            await reload();
        } catch (err) {
            setError(err instanceof Error ? err.message : "Could not create the permission");
        } finally {
            setBusy(false);
        }
    }

    async function copyToken() {
        if (!created) return;
        try {
            await navigator.clipboard.writeText(created.token);
            setCopied(true);
            setTimeout(() => setCopied(false), 1500);
        } catch {
            /* clipboard blocked (http + no permission): the code is on screen anyway */
        }
    }

    // S49: the pair command carries no secret — the token is pasted at the
    // CLI prompt — so copying it to the clipboard is safe.
    async function copyCommand() {
        try {
            await navigator.clipboard.writeText(`llmtuner companion --pair --hub ${hubBase()}`);
            setCmdCopied(true);
            setTimeout(() => setCmdCopied(false), 1500);
        } catch {
            /* same story: it is printed on the page */
        }
    }

    async function probe(p: BridgePermission) {
        setProbing(p.id);
        try {
            const out = await apiFetch<BridgeProbeResult>(`/bridge/permissions/${p.id}/probe`, {
                method: "POST",
            });
            setProbeOut((cur) => ({ ...cur, [p.id]: out }));
        } catch (err) {
            setProbeOut((cur) => ({
                ...cur,
                [p.id]: {
                    ok: false,
                    status: "failed",
                    data: {},
                    detail: err instanceof Error ? err.message : "probe failed",
                },
            }));
        } finally {
            setProbing(null);
            void reload();
        }
    }

    async function doRevoke() {
        const p = revokeTarget;
        setRevokeTarget(null);
        if (!p) return;
        try {
            await apiFetch(`/bridge/permissions/${p.id}/revoke`, { method: "POST" });
            await reload();
        } catch (err) {
            setError(err instanceof Error ? err.message : "Could not revoke");
        }
    }

    return (
        <div className="page">
            <div className="page-eyebrow" style={{ color: "var(--accent-guide)" }}>Hardware bridge</div>
            <h1 className="page-title">
                <Cable size={18} style={{ verticalAlign: -2, marginRight: 6 }} />
                Bridge permissions
            </h1>
            <div className="page-sub">
                Let the hosted app use your Mac's GPU, models and files — only where you allowed it,
                only while you say so. Every grant is scoped and one-click revocable.
            </div>

            {loading && (
                <p className="loading"><VuMeter /> Loading bridge…</p>
            )}
            {error && <p className="form-error" role="alert">{error}</p>}

            {/* The consent form: this click is the opt-in. */}
            <form className="card train-config" onSubmit={createPermission}>
                <div className="field">
                    <label className="label" htmlFor="bridge-name">
                        Device name
                        <span className="hint" tabIndex={0} aria-label="About device names">
                            <HelpCircle size={13} />
                            <span className="hint-bubble">
                                Any label you recognise, e.g. "studio-mac". The companion on the Mac
                                announces itself against this grant.
                            </span>
                        </span>
                    </label>
                    <input
                        id="bridge-name"
                        className="input"
                        placeholder="studio-mac"
                        value={name}
                        maxLength={60}
                        onChange={(e) => setName(e.target.value)}
                        required
                    />
                </div>

                <div className="field">
                    <span className="label">Allowed scopes</span>
                    <div className="iters-presets" role="group" aria-label="Allowed scopes">
                        {SCOPES.map((s) => (
                            <button
                                key={s.kind}
                                type="button"
                                className={`chip${scopes.includes(s.kind) ? " chip-active" : ""}`}
                                aria-pressed={scopes.includes(s.kind)}
                                title={s.blurb}
                                onClick={() => toggleScope(s.kind)}
                            >
                                {s.label}
                            </button>
                        ))}
                    </div>
                </div>

                <button className="btn btn-primary" type="submit" disabled={busy || !name.trim() || scopes.length === 0}>
                    <ShieldAlert size={14} /> Grant bridge access
                </button>
            </form>

            {/* One-time pairing sheet: shown immediately after consent, never re-shown. */}
            {created && (
                <div className="card run-explainer" style={{ marginTop: 14 }}>
                    <div className="run-explainer-heading">
                        <Plug size={14} /> Pair “{created.name}” on the Mac — this token is shown once
                    </div>
                    <p className="run-explainer-item">
                        <strong>Pairing token</strong>
                        <span className="bridge-token">
                            <code>{created.token}</code>
                            <button className="btn btn-ghost btn-sm" onClick={copyToken} aria-label="Copy pairing token">
                                <Copy size={13} /> {copied ? "Copied" : "Copy"}
                            </button>
                        </span>
                    </p>
                    <p className="run-explainer-item">
                        <strong>Run on the Mac — S49 pairing flow</strong>
                        <p>
                            In the llmtuner checkout (or <code>~/.llmtuner</code>), the CLI asks for the
                            token — paste it at the prompt, it is never echoed or stored in shell history:
                        </p>
                        <p>
                            <code>llmtuner companion --pair --hub {hubBase()}</code>
                            <button className="btn btn-ghost btn-sm" onClick={copyCommand} aria-label="Copy pair command">
                                <Copy size={13} /> {cmdCopied ? "Copied" : "Copy"}
                            </button>
                        </p>
                        <p>
                            Then dial out whenever you like with <code>llmtuner companion</code>.
                            Raw fallback (no CLI installed):
                        </p>
                        <p>
                            <code>LLMTUNER_PAIRING_TOKEN=*** python companion/companion.py --hub {hubUrl()} --name {created.name}</code>
                        </p>
                    </p>
                    <p className="run-explainer-item run-explainer-fix">
                        Close this sheet when the Mac is paired. If you lose the token, revoke this
                        permission and grant a fresh one.
                        <button className="btn btn-ghost btn-sm" onClick={() => setCreated(null)}>Dismiss</button>
                    </p>
                </div>
            )}

            {!loading && perms.length === 0 && !error && (
                <EmptyState
                    icon={Cable}
                    tint="primary"
                    title="No devices paired yet"
                    hint="Nothing on the hosted side can reach your Mac until you grant a pairing above. Grants are scoped and revocable."
                />
            )}

            {perms.map((p) => {
                const out = probeOut[p.id];
                return (
                    <div key={p.id} className="card run-card" style={{ marginTop: 12 }}>
                        <div className="run-head">
                            <span className="run-id">{p.name}</span>
                            <span className={`badge ${p.status === "active" ? (p.online ? "badge-success" : "badge-info") : "badge-neutral"}`}>
                                {p.status === "active" && p.online && <span className="pulse-dot" />}
                                {p.status === "active" ? (p.online ? "online" : "granted · offline") : "revoked"}
                            </span>
                            <span className="run-meta">seen {fmtSeen(p.last_seen_at)}</span>
                        </div>
                        <div className="run-meta">
                            scopes: {p.scopes.join(", ")}
                        </div>
                        {p.status === "active" && (
                            <div className="cell-actions">
                                <button
                                    className="btn btn-ghost btn-sm"
                                    onClick={() => probe(p)}
                                    disabled={probing === p.id || !p.scopes.includes("status")}
                                    title={p.scopes.includes("status") ? "Ask the Mac for a status snapshot" : "Grant the status scope to probe"}
                                >
                                    <RefreshCw size={13} /> {probing === p.id ? "Probing…" : "Probe"}
                                </button>
                                <button className="btn btn-danger btn-sm" onClick={() => setRevokeTarget(p)}>
                                    Revoke
                                </button>
                            </div>
                        )}
                        {out && (
                            <p className={out.ok ? "run-explainer-fix" : "run-error"} style={{ marginTop: 8 }}>
                                {out.ok ? (
                                    <>
                                        <ShieldCheck size={13} /> platform={String(out.data.capabilities ? (out.data.capabilities as Record<string, unknown>).platform ?? "?" : "?")} ·
                                        backend {out.data.backend_up ? "up" : "down"} · mlx_lm {JSON.stringify((out.data.capabilities as Record<string, unknown> | undefined)?.mlx_lm ?? "?")}
                                    </>
                                ) : (
                                    <>probe failed: {out.detail}</>
                                )}
                            </p>
                        )}
                        {/* S113: the serve handoff — an `ollama pull` on the Mac,
                            driven from the web. The job (with streamed pull
                            progress) lands in Recent Mac jobs below. */}
                        {p.scopes.includes("serve") && (
                            <div className="cell-actions" style={{ marginTop: 8, alignItems: "center", flexWrap: "wrap", gap: 6 }}>
                                <label className="run-meta" htmlFor={`pull-${p.id}`} style={{ display: "inline-flex", alignItems: "center", gap: 4 }}>
                                    <Download size={13} /> Pull into Ollama:
                                </label>
                                <input
                                    id={`pull-${p.id}`}
                                    className="input"
                                    style={{ maxWidth: 220 }}
                                    placeholder="llama3.2:1b"
                                    value={pullInputs[p.id] ?? ""}
                                    onChange={(e) => setPullInputs((cur) => ({ ...cur, [p.id]: e.target.value }))}
                                    onKeyDown={(e) => { if (e.key === "Enter") { e.preventDefault(); void doPull(p); } }}
                                />
                                <button
                                    className="btn btn-ghost btn-sm"
                                    onClick={() => void doPull(p)}
                                    disabled={pullBusy === p.id || !(pullInputs[p.id] ?? "").trim() || !p.online}
                                    title={p.online
                                        ? "Queue an ollama pull on this Mac"
                                        : "The companion must be running to receive the job"}
                                >
                                    {pullBusy === p.id ? "Dispatching…" : "Pull"}
                                </button>
                                {!p.online && (
                                    <span className="run-meta">companion offline — start it on the Mac before dispatching</span>
                                )}
                            </div>
                        )}
                    </div>
                );
            })}

            {/* S110: recent Mac jobs — S50's hub job table, finally read. */}
            <div className="card" id="jobs-card" style={{ marginTop: 16 }}>
                <div className="label" style={{ display: "flex", alignItems: "center", gap: 6 }}>
                    <History size={14} />
                    Recent Mac jobs
                    <span className="hint" tabIndex={0} aria-label="About Mac job history">
                        <HelpCircle size={13} />
                        <span className="hint-bubble">
                            Every job the hub dispatched to a paired Mac — trains handed off from the
                            Train page, fuses started from a finished job or the pointer ledger below,
                            Ollama pulls from a device card, and probes — newest first. Live loss and
                            stage events keep
                            streaming here, so a reload no longer loses a running job. The table is
                            in-process by design: a hub restart clears the history (the Mac's work is
                            unaffected), and the finished artifacts stay listed under the pointers below.
                        </span>
                    </span>
                </div>
                {!loading && jobs.length === 0 && (
                    <p className="run-meta" style={{ marginTop: 8 }}>
                        No jobs yet. Grant a device the <code>train</code> scope and use
                        {" "}<strong>Train on this Mac</strong> on the Train page — the job shows up here
                        while it runs and stays after it finishes. With <code>fuse</code>/<code>export</code>
                        {" "}granted, finished Mac trains can be fused from their job card below
                        {" "}<strong>Fuse on this Mac</strong>; with <code>serve</code> granted, each device
                        card can pull models into its Ollama.
                    </p>
                )}
                {jobs.map((j) => {
                    const isOpen = openJob === j.job_id;
                    const badge = j.status === "done" ? "badge-success"
                        : j.status === "failed" ? "badge-danger"
                            : "badge-warning";
                    const label = j.status === "done" ? "completed"
                        : j.status === "failed" ? "failed"
                            : j.status === "awaiting_result" ? "running" : "sent";
                    return (
                        <div key={j.job_id} className="run-card" style={{ marginTop: 10 }}>
                            <button
                                type="button"
                                className="btn btn-ghost btn-sm"
                                style={{ width: "100%", textAlign: "left", justifyContent: "flex-start" }}
                                aria-expanded={isOpen}
                                onClick={() => toggleJob(j.job_id)}
                            >
                                {isOpen ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
                                <span className="run-id" style={{ marginLeft: 4 }}>{j.summary || `${j.kind} job`}</span>
                                <span className={`badge ${badge}`} style={{ marginLeft: 8 }}>
                                    {JOB_ACTIVE(j.status) && <span className="pulse-dot" />}
                                    {label}
                                </span>
                            </button>
                            <div className="run-meta" style={{ marginTop: 4 }}>
                                {j.kind} · started {fmtAgo(j.started_at)} · {j.elapsed_s}s elapsed
                                {j.loss_points > 0 && <> · {j.loss_points} loss points</>}
                                {" "}· {j.online ? <><span className="pulse-dot" /> companion online</> : "companion offline"}
                            </div>
                            {isOpen && !jobDetail && (
                                <p className="loading" style={{ marginTop: 6 }}><VuMeter bars={3} /> Loading job…</p>
                            )}
                            {isOpen && jobDetail && jobDetail.job_id === j.job_id && (
                                <>
                                    {jobDetail.events.length > 0 && (
                                        <div className="run-meta" style={{ marginTop: 6 }}>
                                            {jobDetail.events.map((ev, i) => (
                                                <div key={i}>
                                                    {ev.stage}: {ev.detail}
                                                    <span className="run-meta" style={{ marginLeft: 6 }}>{fmtAgo(ev.ts)}</span>
                                                </div>
                                            ))}
                                        </div>
                                    )}
                                    {jobDetail.losses.length > 0 && (
                                        <div style={{ marginTop: 8 }}>
                                            <LossChart points={jobDetail.losses} />
                                        </div>
                                    )}
                                    {jobDetail.status === "done" && (
                                        <div className="run-explainer-fix" style={{ marginTop: 8 }}>
                                            <ShieldCheck size={13} /> Completed on the device
                                            {jobDetail.result && "run_id" in jobDetail.result
                                                ? <> · run #{String(jobDetail.result.run_id ?? "?")}</> : null}
                                            {jobDetail.kind === "fuse"
                                                || (jobDetail.kind === "export" && "size_mb" in (jobDetail.result ?? {})) ? (
                                                <> · fused {String(jobDetail.result?.size_mb ?? "?")} MB</>
                                            ) : null}
                                            {jobDetail.kind === "serve" && (
                                                <> · {(jobDetail.result?.installed ?? false)
                                                    ? <>{String(jobDetail.result?.model ?? "?")} is in Ollama</>
                                                    : <>pull finished but {String(jobDetail.result?.model ?? "?")} not found in Ollama</>}</>
                                            )}
                                            {/* S113: the train→fuse handoff. A completed Mac
                                                train reports its device-local run id — the same
                                                id the fuse job takes — so the loop from web
                                                button to fused model never touches a terminal. */}
                                            {(jobDetail.kind === "train"
                                                && typeof jobDetail.result?.run_id === "number"
                                                && canFuse(jobDetail.permission_id)) && (
                                                <button
                                                    className="btn btn-ghost btn-sm"
                                                    style={{ marginLeft: 8 }}
                                                    onClick={() => doFuse(jobDetail.permission_id, jobDetail.result!.run_id as number)}
                                                    disabled={fuseBusy !== null}
                                                    title="Fuse this run's adapter on the Mac"
                                                >
                                                    <GitMerge size={13} />
                                                    {fuseBusy === `${jobDetail.permission_id}:${jobDetail.result?.run_id}`
                                                        ? "Dispatching…" : "Fuse on this Mac"}
                                                </button>
                                            )}
                                        </div>
                                    )}
                                    {jobDetail.status === "failed" && jobDetail.detail && (
                                        <pre className="run-error" style={{ marginTop: 8 }}>{jobDetail.detail}</pre>
                                    )}
                                    {/* S115 (#46): the fuse paper trail. The companion
                                        leaves a bounded attempt record in the run folder —
                                        the card says WHERE, so the next RCA starts with
                                        evidence instead of a shrug. */}
                                    {jobDetail.status === "failed"
                                        && typeof jobDetail.result?.log === "string"
                                        && jobDetail.result.log && (
                                        <div className="run-explainer-fix" style={{ marginTop: 6 }}>
                                            <FileText size={13} /> Full attempt record on the Mac:{" "}
                                            <code>{String(jobDetail.result.log)}</code>
                                        </div>
                                    )}
                                </>
                            )}
                        </div>
                    );
                })}
            </div>

            {/* S110: the artifact pointer ledger — S26's split, surfaced. */}
            <div className="card" style={{ marginTop: 12 }}>
                <div className="label" style={{ display: "flex", alignItems: "center", gap: 6 }}>
                    <Boxes size={14} />
                    What lives on your Mac
                    <span className="hint" tabIndex={0} aria-label="About device artifacts">
                        <HelpCircle size={13} />
                        <span className="hint-bubble">
                            The hosted side keeps only pointers — name, size, fingerprint, a path string
                            it never opens. The adapter / fused model / GGUF bytes stay on the Mac that
                            trained them (the split drawn at S26). Forgetting a pointer tidies this list;
                            nothing on the Mac changes, and the companion will re-report the file next
                            time it inventories.
                        </span>
                    </span>
                </div>
                {!loading && artifacts.length === 0 && (
                    <p className="run-meta" style={{ marginTop: 8 }}>
                        Nothing reported yet. After a Mac train finishes, its adapter and any exports
                        appear here as metadata.
                    </p>
                )}
                {artifacts.map((a) => (
                    <div key={a.id} className="run-card" style={{ marginTop: 10 }}>
                        <div className="run-head">
                            <span className="run-id">{a.name}</span>
                            <span className="badge badge-info">{a.kind}</span>
                            <span className="badge badge-neutral">run #{a.device_run_id}</span>
                            <span className="run-meta">
                                {a.device_name ?? "device"}{" "}
                                {a.device_online ? <><span className="pulse-dot" />online</> : "offline"}
                                {" · "}seen {fmtSeen(a.last_seen_at)}
                            </span>
                        </div>
                        <div className="run-meta">
                            {fmtBytes(a.size_bytes)}
                            {a.base_model && <> · base {a.base_model}</>}
                            {a.sha256 && <> · sha {a.sha256.slice(0, 12)}…</>}
                        </div>
                        {a.device_path && (
                            <div className="run-meta" style={{ fontFamily: "var(--mono, monospace)", wordBreak: "break-all" }}>
                                {a.device_path}
                            </div>
                        )}
                        <div className="cell-actions">
                            {/* S113: the ledger is the durable fuse door — job
                                cards clear on a hub restart, pointers survive.
                                An adapter row's device_run_id is exactly what
                                the fuse job takes. */}
                            {a.kind === "adapter" && a.device_online && canFuse(a.permission_id) && (
                                <button
                                    className="btn btn-ghost btn-sm"
                                    onClick={() => doFuse(a.permission_id, a.device_run_id)}
                                    disabled={fuseBusy !== null}
                                    title={`Fuse run ${a.device_run_id} on ${a.device_name ?? "the Mac"}`}
                                >
                                    <GitMerge size={13} />
                                    {fuseBusy === `${a.permission_id}:${a.device_run_id}`
                                        ? "Dispatching…" : "Fuse on this Mac"}
                                </button>
                            )}
                            <button
                                className="btn btn-ghost btn-sm"
                                onClick={() => setForgetTarget(a)}
                                disabled={forgetBusy}
                            >
                                <Trash2 size={13} /> Forget pointer
                            </button>
                        </div>
                    </div>
                ))}
            </div>

            <ConfirmDialog
                open={forgetTarget !== null}
                title="Forget this pointer"
                confirmLabel="Forget"
                message={
                    <>
                        Remove <strong>{forgetTarget?.name}</strong> from the hosted ledger?
                        Only the pointer is erased — the file itself lives on
                        {" "}{forgetTarget?.device_name ?? "your Mac"} and is untouched. If the companion
                        still sees it, the next inventory report brings the row back.
                    </>
                }
                onConfirm={doForget}
                onCancel={() => setForgetTarget(null)}
            />

            <ConfirmDialog
                open={revokeTarget !== null}
                title="Revoke bridge access"
                confirmLabel="Revoke"
                message={
                    <>
                        Immediately cut <strong>{revokeTarget?.name}</strong>'s hardware access?
                        Its live connection is closed on the spot, the pairing token stops working,
                        and the Mac must be re-paired with a fresh grant to come back.
                    </>
                }
                onConfirm={doRevoke}
                onCancel={() => setRevokeTarget(null)}
            />
        </div>
    );
}
