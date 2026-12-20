"""S25 (#28) — the opt-in bridge: explicit prompt, scoped + revocable
hardware access, and the hub endpoint the Mac companion dials into.

S26 (#29) adds the data-split surface: device artifact *bytes* never cross
to the host — only a metadata manifest does, via the companion's `artifacts`
frame, recorded in the device_artifacts ledger and readable/forgettable
through the REST endpoints below. Nothing in this module opens a device path.

REST surface (JWT-authenticated, per-user rows):
    POST /api/bridge/permissions              consent act; token returned once
    POST /api/bridge/pair                     S49 redemption pre-flight (token
                                              in the body, no JWT, throttled)
    GET  /api/bridge/permissions              list mine (+ online flag)
    POST /api/bridge/permissions/{id}/revoke  revoke *and* drop the live socket
    POST /api/bridge/permissions/{id}/probe   scoped `status` round-trip
    POST /api/bridge/permissions/{id}/train   S50 handoff: queue a `train` job
                                              on the Mac, returns a job id now
    POST /api/bridge/permissions/{id}/fuse    S113 handoff: fuse a device run's
                                              adapter (fuse/export scope)
    POST /api/bridge/permissions/{id}/serve   S113 handoff: `ollama pull` a
                                              base model onto the Mac
    GET  /api/bridge/jobs                     S50: my recent hub jobs (slim)
    GET  /api/bridge/jobs/{job_id}            S50: one job — status + streamed
                                              events + loss curve
    GET  /api/bridge/artifacts                device-artifact metadata ledger (mine)
    DELETE /api/bridge/artifacts/{id}         forget one pointer (bytes never lived here)

WebSocket surface (pairing-token authenticated, no user JWT by design — the
token inside the hello frame is the consent proof, matching the protocol S24
shipped; the token never travels in a URL):
    WS /companion/ws    hello -> welcome, then event/result/artifacts frames
                        fold in (artifacts get an `artifacts_ack` back)

`fuse` and `export` share one companion implementation upstream; scoping
either is honest, both dispatch. Hub state lives per-process — see
core/bridge.py for the multi-worker caveat.
"""

import json
import time
from datetime import datetime, timezone

from fastapi import (APIRouter, Depends, HTTPException, Request, WebSocket,
                     WebSocketDisconnect, status)
from pydantic import ValidationError
from sqlalchemy.orm import Session

from core import bridge
from core.rate_limit import pair_limiter
from core.security import get_current_user
from database import get_db
from models.bridge import BridgePermission
from models.dataset import Dataset
from models.device_artifact import DeviceArtifact
from models.qa_pair import QAPair
from models.user import User
from schemas.bridge import (
    ArtifactsFrame,
    BridgeFuseRequest,
    BridgePairRequest,
    BridgePermissionCreate,
    BridgeServeRequest,
    BridgeTrainRequest,
)

MAX_ACTIVE_PERMISSIONS = 20

router = APIRouter(prefix="/api/bridge", tags=["bridge"])
ws_router = APIRouter(tags=["bridge"])

PROBE_TIMEOUT_S = 20.0

# S50: the companion's own train deadline is 2h (companion TRAIN_DEADLINE_S);
# the hub waits that plus slack, then fails the job itself. A dead companion
# is failed on disconnect long before this — see bridge.dispatch_job.
TRAIN_RESULT_TIMEOUT_S = 2 * 3600 + 600

# S113: the companion caps its fuse subprocess at 1 h (job_fuse timeout);
# the hub waits that plus slack. An ollama pull has no device-side timeout
# (multi-GB downloads), so the hub gives it the same life as a train.
FUSE_RESULT_TIMEOUT_S = 3600 + 600
SERVE_RESULT_TIMEOUT_S = 2 * 3600 + 600

# Train payloads carry the dataset CONTENT to the Mac (the device trains on
# its own copy; S26's byte rule is device→host, this is user data the user
# asked to train with). The companion's inbound frame cap is 1 MiB, so the
# hosted side enforces honest caps instead of letting a giant dataset fail
# mid-frame at the socket.
MAX_BRIDGE_TRAIN_PAIRS = 400
MAX_BRIDGE_TRAIN_CHARS = 500_000

# S49: anonymous redemption attempts per peer before the window fills.
# A 32-char urlsafe token is not guessable at 12/min, and a legitimate
# user never redeems more than a handful per session.
PAIR_ATTEMPTS_PER_WINDOW = 12
PAIR_WINDOW_S = 60.0


def _serialize(perm: BridgePermission) -> dict:
    try:
        scopes = json.loads(perm.scopes or "[]")
    except json.JSONDecodeError:
        scopes = []
    try:
        caps = json.loads(perm.last_capabilities) if perm.last_capabilities else None
    except json.JSONDecodeError:
        caps = None
    return {
        "id": perm.id,
        "name": perm.name,
        "scopes": scopes,
        "status": perm.status,
        "online": perm.id in bridge.SESSIONS,
        "last_capabilities": caps,
        "last_seen_at": perm.last_seen_at,
        "created_at": perm.created_at,
        "revoked_at": perm.revoked_at,
    }


def _get_own_permission(db: Session, current_user: User, permission_id: int) -> BridgePermission:
    perm = (
        db.query(BridgePermission)
        .filter(BridgePermission.id == permission_id,
                BridgePermission.user_id == current_user.id)
        .first()
    )
    if perm is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,
                            detail="Bridge permission not found")
    return perm


@router.post("/permissions", status_code=status.HTTP_201_CREATED)
def create_permission(
    body: BridgePermissionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    active = (
        db.query(BridgePermission)
        .filter(BridgePermission.user_id == current_user.id,
                BridgePermission.status == "active")
        .count()
    )
    if active >= MAX_ACTIVE_PERMISSIONS:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"too many active bridge permissions (max {MAX_ACTIVE_PERMISSIONS})",
        )

    token = bridge.new_pairing_token()
    perm = BridgePermission(
        user_id=current_user.id,
        name=body.name.strip(),
        scopes=json.dumps(body.scopes),
        token_hash=bridge.hash_token(token),
        status="active",
    )
    db.add(perm)
    db.commit()
    db.refresh(perm)
    out = _serialize(perm)
    out["token"] = token  # the ONLY time the plaintext leaves the server
    return out


@router.get("/permissions")
def list_permissions(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    rows = (
        db.query(BridgePermission)
        .filter(BridgePermission.user_id == current_user.id)
        .order_by(BridgePermission.id.desc())
        .all()
    )
    return [_serialize(p) for p in rows]


@router.post("/permissions/{permission_id}/revoke")
async def revoke_permission(
    permission_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    perm = _get_own_permission(db, current_user, permission_id)
    if perm.status != "revoked":
        perm.status = "revoked"
        perm.revoked_at = datetime.now(timezone.utc)
        db.commit()
    # Revocation is not "eventually": a live session dies on the spot.
    dropped = await bridge.disconnect_permission(perm.id)
    out = _serialize(perm)
    out["dropped_live_session"] = dropped
    return out


@router.post("/permissions/{permission_id}/probe")
async def probe_permission(
    permission_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Round-trip the companion's read-only `status` job. Scope is checked
    against the *database* row (not just the session cache), so a grant that
    was revoked and re-paired cannot sneak through a stale socket."""
    perm = _get_own_permission(db, current_user, permission_id)
    if perm.status != "active":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT,
                            detail="Bridge permission is revoked")
    try:
        scopes = json.loads(perm.scopes or "[]")
    except json.JSONDecodeError:
        scopes = []
    if "status" not in scopes:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This bridge permission does not include the 'status' scope",
        )
    try:
        record = await bridge.send_job(perm.id, "status")
    except LookupError:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT,
                            detail="No live companion on this permission (is it running?)")
    finished = await bridge.await_job(record.job_id, timeout_s=PROBE_TIMEOUT_S)
    return {
        "ok": finished.status == "done",
        "status": finished.status,
        "data": finished.result,
        "detail": finished.detail,
    }


# ── S50: the train handoff ─────────────────────────────────────────────────
#
# "Train on this Mac", end to end: the web shell POSTs here, the hub pushes a
# `train` job frame down the already-paired companion socket, the companion
# materializes the dataset on the device and runs its local MLX pipeline,
# and its `event` frames (stage lines + loss chunks) fold into the hub's job
# record while it goes. The HTTP side never waits for the run — the browser
# polls GET /api/bridge/jobs/{job_id}. Scope/consent checks follow the probe
# path exactly: DB scopes decide, live session required, nothing runs on a
# revoked grant.

@router.post("/permissions/{permission_id}/train", status_code=status.HTTP_202_ACCEPTED)
async def train_on_companion(
    permission_id: int,
    body: BridgeTrainRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    perm = _get_own_permission(db, current_user, permission_id)
    if perm.status != "active":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT,
                            detail="Bridge permission is revoked")
    try:
        scopes = json.loads(perm.scopes or "[]")
    except json.JSONDecodeError:
        scopes = []
    if "train" not in scopes:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This bridge permission does not include the 'train' scope",
        )

    dataset = (
        db.query(Dataset)
        .filter(Dataset.id == body.dataset_id, Dataset.user_id == current_user.id)
        .first()
    )
    if dataset is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dataset not found")

    pairs = (
        db.query(QAPair)
        .filter(QAPair.dataset_id == dataset.id)
        .order_by(QAPair.id)
        .all()
    )
    if not pairs:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST,
                            detail="Dataset has no QA pairs to train on")
    if len(pairs) > MAX_BRIDGE_TRAIN_PAIRS:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(f"bridge training carries up to {MAX_BRIDGE_TRAIN_PAIRS} QA pairs "
                    f"(this dataset has {len(pairs)}) — slim it or run `llmtuner up` on the Mac"),
        )
    total_chars = sum(len(p.question or "") + len(p.answer or "") for p in pairs)
    if total_chars > MAX_BRIDGE_TRAIN_CHARS:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(f"dataset too large for one bridge job ({total_chars} chars > "
                    f"{MAX_BRIDGE_TRAIN_CHARS}) — slim it or run `llmtuner up` on the Mac"),
        )

    payload: dict = {
        # dataset_id stays for information/logging; hosted_dataset is the
        # content the companion writes into its own local DB before training.
        "dataset_id": dataset.id,
        "iters": body.iters,
        "lora_rank": body.lora_rank,
        "lora_alpha": body.lora_alpha,
        "hosted_dataset": {
            "hosted_id": dataset.id,
            "name": dataset.name[:120],
            "pairs": [{"question": p.question, "answer": p.answer} for p in pairs],
        },
    }
    if body.learning_rate is not None:
        payload["learning_rate"] = body.learning_rate
    if body.base_model:
        payload["base_model"] = body.base_model.strip()

    summary = f"{dataset.name} · {body.iters} iters"
    try:
        record = await bridge.dispatch_job(
            perm.id, "train", payload, summary=summary,
            timeout_s=TRAIN_RESULT_TIMEOUT_S,
        )
    except LookupError:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT,
                            detail="No live companion on this permission (is it running?)")
    except PermissionError:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,
                            detail="The paired session does not carry the 'train' scope")
    return {
        "job_id": record.job_id,
        "kind": record.kind,
        "status": record.status,
        "companion": perm.name,
        "summary": summary,
    }


# ── S113: the fuse + serve handoffs ────────────────────────────────────────
#
# The bridge shipped five scopes, the companion implemented fuse and serve
# handlers, the Bridge page offered the checkboxes — and for six weeks no
# web surface ever dispatched them. `status` was reachable via Probe,
# `train` via the Train page; `fuse`/`export`/`serve` were dead scopes.
# These two doors close that loop with the exact same contract as train:
# DB scopes decide consent, a live session is required, nothing runs on a
# revoked grant, and the HTTP side never waits — the browser polls the job.

@router.post("/permissions/{permission_id}/fuse", status_code=status.HTTP_202_ACCEPTED)
async def fuse_on_companion(
    permission_id: int,
    body: BridgeFuseRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Queue a fuse job for a DEVICE-LOCAL run id (what a completed train
    job reports in its result; what S26 artifact pointers carry). `fuse`
    and `export` share one companion implementation upstream (job_fuse),
    so either scope honestly gates the door; the frame carries whichever
    scope the grant actually lists, keeping send_job's live-session check
    meaningful for old pairings that granted `export` alone."""
    perm = _get_own_permission(db, current_user, permission_id)
    if perm.status != "active":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT,
                            detail="Bridge permission is revoked")
    try:
        scopes = json.loads(perm.scopes or "[]")
    except json.JSONDecodeError:
        scopes = []
    if "fuse" not in scopes and "export" not in scopes:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This bridge permission does not include the 'fuse' (or 'export') scope",
        )
    kind = "fuse" if "fuse" in scopes else "export"

    summary = f"fuse run {body.run_id} on the Mac"
    try:
        record = await bridge.dispatch_job(
            perm.id, kind, {"run_id": body.run_id},
            summary=summary, timeout_s=FUSE_RESULT_TIMEOUT_S,
        )
    except LookupError:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT,
                            detail="No live companion on this permission (is it running?)")
    except PermissionError:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="The paired session does not carry the 'fuse'/'export' scope "
                   "(re-pair to pick up the fresh grant)",
        )
    return {
        "job_id": record.job_id,
        "kind": record.kind,
        "status": record.status,
        "companion": perm.name,
        "summary": summary,
    }


@router.post("/permissions/{permission_id}/serve", status_code=status.HTTP_202_ACCEPTED)
async def serve_on_companion(
    permission_id: int,
    body: BridgeServeRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Queue an `ollama pull` of a base-model tag on the Mac (the serve
    scope; the companion verifies the tag against its /api/tags afterward
    and streams pull progress as job events). Pulling into the device's
    Ollama is the honest serve handoff today — serving a fused artifact
    under a tag waits for #29, and this endpoint never pretends otherwise."""
    perm = _get_own_permission(db, current_user, permission_id)
    if perm.status != "active":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT,
                            detail="Bridge permission is revoked")
    try:
        scopes = json.loads(perm.scopes or "[]")
    except json.JSONDecodeError:
        scopes = []
    if "serve" not in scopes:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This bridge permission does not include the 'serve' scope",
        )

    summary = f"ollama pull {body.model}"
    try:
        record = await bridge.dispatch_job(
            perm.id, "serve", {"model": body.model},
            summary=summary, timeout_s=SERVE_RESULT_TIMEOUT_S,
        )
    except LookupError:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT,
                            detail="No live companion on this permission (is it running?)")
    except PermissionError:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="The paired session does not carry the 'serve' scope "
                   "(re-pair to pick up the fresh grant)",
        )
    return {
        "job_id": record.job_id,
        "kind": record.kind,
        "status": record.status,
        "companion": perm.name,
        "summary": summary,
    }


def _slim_job_view(record: bridge.JobRecord) -> dict:
    return {
        "job_id": record.job_id,
        "permission_id": record.permission_id,
        "kind": record.kind,
        "status": record.status,
        "detail": record.detail,
        "summary": record.summary,
        "started_at": record.started_at,
        "elapsed_s": round(time.time() - record.started_at, 1),
        "online": record.permission_id in bridge.SESSIONS,
        "loss_points": len(record.losses),
    }


@router.get("/jobs")
def list_bridge_jobs(current_user: User = Depends(get_current_user)):
    """My recent hub jobs (newest first). The table is in-process by design
    — restart clears it, the same as the sessions beside it."""
    return [_slim_job_view(r) for r in bridge.list_jobs_for_user(current_user.id)]


@router.get("/jobs/{job_id}")
def read_bridge_job(
    job_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    record = bridge.JOBS.get(job_id)
    if record is None or record.user_id != current_user.id:
        # Same 404 wording either way: other users' job ids are not leaked.
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Bridge job not found")
    return bridge.get_job_view(record)


# ── S49: the redemption check for `llmtuner companion --pair` ──────────────
#
# The web shell already mints tokens (that is the S25 consent act). This
# endpoint is the CLI's pre-flight: paste the token, POST it here (body only,
# never the URL), get back *what you are about to grant the Mac* — name,
# scopes, online flag — or a crisp 401 instead of a silent reconnect loop.
# No user JWT: the pairing token is the consent proof, exactly like the WS
# hello frame. Which means it is anonymous by design, so failed redemptions
# burn a sliding window per peer and the answer never distinguishes
# "unknown token" from "revoked token".

@router.post("/pair")
def redeem_pairing_token(
    body: BridgePairRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    peer = request.client.host if request.client else "unknown-peer"
    key = f"pair:{peer}"
    allowed, retry_after = pair_limiter.allow(
        key, PAIR_ATTEMPTS_PER_WINDOW, PAIR_WINDOW_S)
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="too many failed pairing attempts — wait before retrying",
            headers={"Retry-After": str(int(retry_after))},
        )

    perm = (
        db.query(BridgePermission)
        .filter(BridgePermission.token_hash == bridge.hash_token(body.token))
        .first()
    )
    if perm is None or perm.status != "active":
        # Same wording as the hub's hello rejection; no oracle here either.
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="pairing token rejected — no active bridge permission matches",
        )
    pair_limiter.clear(key)  # success frees the honest user from their past typos

    try:
        scopes = json.loads(perm.scopes or "[]")
    except json.JSONDecodeError:
        scopes = []
    return {
        "paired": True,
        "permission_id": perm.id,
        "name": perm.name,
        "granted_scopes": scopes,
        "protocol": bridge.PROTOCOL,
        "ws_path": "/companion/ws",
        "already_online": perm.id in bridge.SESSIONS,
    }


# ── S26 (#29): the device-artifact metadata ledger ─────────────────────────
#
# The split rule in one sentence: artifact BYTES stay on the Mac; the hosted
# DB keeps pointers only. These rows are written exclusively by a paired
# companion's `artifacts` frame (below) and are metadata-safe to list.
# Nothing in the hosted app opens, stats, or serves a device path.

def _artifact_out(row: DeviceArtifact, perm: BridgePermission | None) -> dict:
    return {
        "id": row.id,
        "permission_id": row.permission_id,
        "device_name": perm.name if perm else None,
        "device_online": bool(perm and row.permission_id in bridge.SESSIONS),
        "device_run_id": row.device_run_id,
        "kind": row.kind,
        "name": row.name,
        "base_model": row.base_model,
        "size_bytes": row.size_bytes,
        "sha256": row.sha256,
        "device_path": row.device_path,  # display-only pointer; never resolved host-side
        "first_reported_at": row.first_reported_at,
        "last_seen_at": row.last_seen_at,
    }


@router.get("/artifacts")
def list_device_artifacts(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    rows = (
        db.query(DeviceArtifact)
        .filter(DeviceArtifact.user_id == current_user.id)
        .order_by(DeviceArtifact.id.desc())
        .all()
    )
    perms = {p.id: p for p in db.query(BridgePermission).all()}
    return [_artifact_out(r, perms.get(r.permission_id)) for r in rows]


@router.delete("/artifacts/{artifact_id}", status_code=status.HTTP_204_NO_CONTENT)
def forget_device_artifact(
    artifact_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Forget the pointer. The bytes were never hosted, so there is nothing
    else to delete here — that is the point of the split."""
    row = (
        db.query(DeviceArtifact)
        .filter(DeviceArtifact.id == artifact_id,
                DeviceArtifact.user_id == current_user.id)
        .first()
    )
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,
                            detail="Device artifact record not found")
    db.delete(row)
    db.commit()


def _store_artifacts_frame(db: Session, perm: BridgePermission, frame: ArtifactsFrame) -> int:
    """Upsert one manifest frame into the ledger, keyed by the consent that
    reported it: (permission, device_run_id, kind). Re-reports refresh
    metadata + last_seen instead of duplicating. Returns stored count."""
    now = datetime.now(timezone.utc)
    for item in frame.items:
        row = (
            db.query(DeviceArtifact)
            .filter(DeviceArtifact.permission_id == perm.id,
                    DeviceArtifact.device_run_id == item.device_run_id,
                    DeviceArtifact.kind == item.kind)
            .first()
        )
        if row is None:
            row = DeviceArtifact(
                user_id=perm.user_id,
                permission_id=perm.id,
                device_run_id=item.device_run_id,
                kind=item.kind,
            )
            db.add(row)
        row.name = item.name
        row.base_model = item.base_model
        row.size_bytes = item.size_bytes
        row.sha256 = item.sha256
        row.device_path = item.device_path
        row.last_seen_at = now
    db.commit()
    return len(frame.items)


@ws_router.websocket("/companion/ws")
async def companion_hub(websocket: WebSocket, db: Session = Depends(get_db)):
    """Hub side of the S24 dial-out protocol (llmtuner-companion/0).

    Uses the shared get_db dependency (overridable in tests) rather than a
    private SessionLocal; the session idles for the life of the socket,
    which is fine at single-Mac-per-permission scale.
    """
    await websocket.accept()
    permission_id: int | None = None
    perm: BridgePermission | None = None
    session: bridge.HubSession | None = None
    try:
        hello = json.loads(await websocket.receive_text())
        if (
            not isinstance(hello, dict)
            or hello.get("type") != "hello"
            or hello.get("protocol") != bridge.PROTOCOL
            or not hello.get("token")
        ):
            raise bridge.rejected("expected a hello frame for protocol " + bridge.PROTOCOL)

        perm = (
            db.query(BridgePermission)
            .filter(BridgePermission.token_hash == bridge.hash_token(str(hello["token"])))
            .first()
        )
        if perm is None or perm.status != "active":
            raise bridge.rejected("pairing token rejected — no active bridge permission matches")

        scopes = json.loads(perm.scopes or "[]")
        caps = hello.get("capabilities") or {}
        perm.last_capabilities = json.dumps(caps)[:2000]
        perm.last_seen_at = datetime.now(timezone.utc)
        db.commit()

        session = await bridge.register_session(
            websocket,
            permission_id=perm.id,
            user_id=perm.user_id,
            name=str(hello.get("name") or perm.name),
            scopes=scopes,
        )
        permission_id = perm.id

        await websocket.send_json({
            "type": "welcome",
            "companion_id": session.companion_id,
            "hub_protocol": bridge.PROTOCOL,
            "granted_scopes": list(session.scopes),
        })

        while True:
            msg = json.loads(await websocket.receive_text())
            if not isinstance(msg, dict):
                continue
            mtype = msg.get("type")
            if mtype in ("event", "result"):
                bridge.ingest_message(permission_id, msg)
            elif mtype == "artifacts" and perm is not None:
                # S26 (#29): metadata-only manifest of files that stay on the
                # device. Validate, upsert pointers, ack. Never touch paths.
                try:
                    frame = ArtifactsFrame.model_validate(msg)
                except ValidationError as err:
                    await websocket.send_json({
                        "type": "artifacts_ack", "ok": False,
                        "stored": 0, "detail": str(err)[:400],
                    })
                    continue
                stored = _store_artifacts_frame(db, perm, frame)
                await websocket.send_json({"type": "artifacts_ack", "ok": True,
                                          "stored": stored})
    except bridge.CompanionHelloRejected as err:
        try:
            await websocket.send_json({"type": "error", "detail": str(err)})
            await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        except Exception:
            pass
    except WebSocketDisconnect:
        pass
    except (json.JSONDecodeError, TypeError):
        try:
            await websocket.send_json({"type": "error", "detail": "non-JSON frame"})
            await websocket.close(code=status.WS_1003_UNSUPPORTED_DATA)
        except Exception:
            pass
    finally:
        if permission_id is not None:
            bridge.unregister_session(permission_id, session)
