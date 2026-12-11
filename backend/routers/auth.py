import json
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import JSONResponse
from fastapi.security import OAuth2PasswordRequestForm
from jose import JWTError, jwt
from sqlalchemy.orm import Session

from config import settings
from database import get_db
from models.bridge import BridgePermission
from models.chat_message import ChatMessage
from models.chat_session import ChatSession
from models.dataset import Dataset
from models.device_artifact import DeviceArtifact
from models.fine_tuned_model import FineTunedModel
from models.qa_pair import QAPair
from models.training_run import TrainingRun
from models.user import User
from schemas.user import AccountDelete, PasswordChange, UserCreate, UserOut, UserUpdate
from schemas.token import Token
from core.rate_limit import signup_limiter, login_limiter
from core.onboarding import best_effort_seed
from core.security import (
    get_current_user,
    hash_password,
    is_service_lane,
    oauth2_scheme,
    resolve_service_lane,
    verify_password,
    create_access_token,
)

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.get("/config")
def auth_config():
    """Phase 6 slice 3: frontend uses this to detect local mode and skip login."""
    return {"local_mode": settings.local_mode}


@router.post("/signup", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def signup(user_in: UserCreate, request: Request, db: Session = Depends(get_db)):
    # S15 (#17): shared-instance hardening. Attempts (not just successes)
    # count against a per-client-IP sliding window, so duplicate-email
    # probing can't burn the hour for free. The key is the TCP peer from
    # request.client (no X-Forwarded-For trust — nothing runs behind a
    # proxy today, and a spoofable header would defeat the limit).
    peer = request.client.host if request.client else "unknown-peer"
    allowed, retry_after = signup_limiter.allow(
        peer, settings.signup_rate_limit_per_hour, 3600.0
    )
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many signup attempts from this address. Try again later.",
            headers={"Retry-After": str(int(retry_after))},
        )
    existing_user = db.query(User).filter(User.email == user_in.email).first()
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already registered",
        )
    user = User(
        email=user_in.email,
        hashed_password=hash_password(user_in.password),
        display_name=user_in.display_name,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    # S71: first-run onboarding. New human accounts get the 10-pair starter
    # demo dataset so Train is usable from minute one (see core/onboarding).
    # Best-effort by contract: signup has already committed; a seed failure
    # logs and rolls back only the seed, never the account.
    best_effort_seed(db, user)
    return user


@router.post("/login", response_model=Token)
def login(
    request: Request,
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
):
    # S44: credential-stuffing pass. Only FAILED attempts burn the window, so
    # a legitimate user is never locked out by someone else hammering the same
    # (IP, email); a success clears the key. Same no-XFF-trust rationale as
    # signup above — this box is not behind a proxy.
    peer = request.client.host if request.client else "unknown-peer"
    key = f"{peer}|{(form_data.username or '').lower()}"
    user = db.query(User).filter(User.email == form_data.username).first()
    if not user or not verify_password(form_data.password, user.hashed_password):
        allowed, retry_after = login_limiter.allow(
            key, settings.login_failed_limit_per_minute, 60.0
        )
        if not allowed:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many failed login attempts. Try again later.",
                headers={"Retry-After": str(int(retry_after))},
            )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
        )
    login_limiter.clear(key)
    access_token = create_access_token(subject=str(user.id))
    return {"access_token": access_token, "token_type": "bearer"}


@router.get("/me", response_model=UserOut)
def read_current_user(current_user: User = Depends(get_current_user)):
    return current_user


# --- S64: the Settings page surface ---------------------------------------
# Account editing (display name, password rotation), an honest answer to
# "who am I and when does this token die" (GET /session), and the raw
# materials. No new tables, no migration: display_name and hashed_password
# already live on users; the session view decodes the CALLER's own token —
# a JWT is self-contained, so there is nothing to store per session.

@router.patch("/me", response_model=UserOut)
def update_current_user(
    body: UserUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # Email is deliberately NOT editable: it is the login key, and the
    # lane-*/local@ identities are synthetic (S8/S-phase6). Service lanes
    # get read/create/queue only (same S8 rule as the delete endpoints) —
    # renaming a lane's auto-provisioned user would silently rewrite the
    # identity every agent on that lane shares.
    if is_service_lane(current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Service lanes cannot change account settings",
        )
    current_user.display_name = body.display_name
    db.commit()
    db.refresh(current_user)
    return current_user


@router.post("/password")
def change_password(
    body: PasswordChange,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Rotate your own password. Stateless JWTs already issued keep working
    until their natural expiry (there is no server-side session to kill, by
    the same S16 decision that keeps log-in tokenless); that window is
    `access_token_expire_minutes` — 60 by default — and the response names
    it so the UI can say so honestly."""
    if is_service_lane(current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Service lanes authenticate by token, not password",
        )
    # S44-shaped throttle: only FAILED current-password checks burn the
    # window, keyed per (peer, user) so another lane on the same box can't
    # lock you out of your own rotation. A success clears the key.
    peer = request.client.host if request.client else "unknown-peer"
    key = f"pwchange:{peer}|{current_user.id}"
    if not verify_password(body.current_password, current_user.hashed_password):
        allowed, retry_after = login_limiter.allow(
            key, settings.login_failed_limit_per_minute, 60.0
        )
        if not allowed:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many failed password attempts. Try again later.",
                headers={"Retry-After": str(int(retry_after))},
            )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect",
        )
    login_limiter.clear(key)
    current_user.hashed_password = hash_password(body.new_password)
    db.commit()
    return {
        "changed": True,
        "jwt_ttl_minutes": settings.access_token_expire_minutes,
    }


@router.get("/session")
def session_info(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """What is this connection actually running on? Three auth shapes
    exist (user JWT, service lane token, local-mode bypass) and the
    Settings page refuses to guess: we report the real one. Never echoes
    the token itself — exp/sub/algorithm are claims the caller already
    holds; the signature stays on the server side."""
    out = {
        "mode": "other",
        "subject": None,
        "algorithm": settings.jwt_algorithm,
        "expires_at": None,
        "expires_in_seconds": None,
        "jwt_ttl_minutes": settings.access_token_expire_minutes,
        "local_mode": settings.local_mode,
        "lane": getattr(current_user, "lane_name", None),
    }

    # Lane wins over decode: lane tokens are opaque by configuration.
    lane = resolve_service_lane(token)
    if lane is not None:
        out["mode"] = "service_lane"
        out["subject"] = f"lane-{lane.name}"
        return out

    try:
        payload = jwt.decode(
            token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm]
        )
    except JWTError:
        payload = None
    if payload is not None and payload.get("sub") is not None:
        out["mode"] = "jwt"
        out["subject"] = str(payload["sub"])
        exp = payload.get("exp")
        if exp is not None:
            out["expires_at"] = datetime.fromtimestamp(exp, tz=timezone.utc).isoformat()
            out["expires_in_seconds"] = int(exp - datetime.now(timezone.utc).timestamp())
        return out

    if settings.local_mode:
        out["mode"] = "local"
        out["subject"] = str(current_user.id)
    return out


# --- S104: data ownership (ROADMAP Phase 6 "hosted side keeps only account
# and metadata" — plus the corollaries nobody had shipped yet: you can GET ALL
# of it back, and you can make the hosted side forget it). A public instance
# where sign-up is one form away needs both: "export my data" is trust,
# "delete my account" is the exit door. No new tables, no migration — this is
# the ownership graph the S44 indexes already describe, read once and swept
# once. Both static paths (like /me, /session), so nothing int-shaped can
# swallow them.

def _iso(value) -> str | None:
    """DateTime columns come back tz-aware from sqlite; render honestly."""
    return value.isoformat() if isinstance(value, datetime) else (value or None)


@router.get("/export")
def export_account_data(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Everything the hosted side knows about THIS account, as one JSON
    document (attachment download). Reads are owner-scoped exactly like the
    rest of the API — the payload contains only current_user's rows. What is
    deliberately NOT here: password hashes (verify_password material, never
    exported), bridge token hashes (bearer secrets at rest), and any file
    bytes — GGUF/adapter paths are device-local per S26, the hosted rows are
    metadata and this export proves that claim by shipping only metadata."""
    uid = current_user.id

    datasets = (
        db.query(Dataset).filter(Dataset.user_id == uid).order_by(Dataset.id).all()
    )
    ds_ids = [d.id for d in datasets]
    pairs = (
        db.query(QAPair)
        .filter(QAPair.dataset_id.in_(ds_ids))
        .order_by(QAPair.dataset_id, QAPair.id)
        .all()
        if ds_ids
        else []
    )
    pairs_by_ds: dict[int, list] = {}
    for p in pairs:
        pairs_by_ds.setdefault(p.dataset_id, []).append(p)

    runs = (
        db.query(TrainingRun)
        .filter(TrainingRun.user_id == uid)
        .order_by(TrainingRun.id)
        .all()
    )
    models = (
        db.query(FineTunedModel)
        .filter(FineTunedModel.user_id == uid)
        .order_by(FineTunedModel.id)
        .all()
    )
    sessions = (
        db.query(ChatSession)
        .filter(ChatSession.user_id == uid)
        .order_by(ChatSession.id)
        .all()
    )
    s_ids = [s.id for s in sessions]
    messages = (
        db.query(ChatMessage)
        .filter(ChatMessage.chat_session_id.in_(s_ids))
        .order_by(ChatMessage.chat_session_id, ChatMessage.id)
        .all()
        if s_ids
        else []
    )
    msgs_by_s: dict[int, list] = {}
    for m in messages:
        msgs_by_s.setdefault(m.chat_session_id, []).append(m)

    perms = (
        db.query(BridgePermission)
        .filter(BridgePermission.user_id == uid)
        .order_by(BridgePermission.id)
        .all()
    )
    artifacts = (
        db.query(DeviceArtifact)
        .filter(DeviceArtifact.user_id == uid)
        .order_by(DeviceArtifact.id)
        .all()
    )

    def scopes_of(text: str | None) -> list:
        try:
            parsed = json.loads(text or "[]")
            return parsed if isinstance(parsed, list) else []
        except (TypeError, ValueError):
            return []

    payload = {
        "schema": "llmtuner-account-export/1",
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "note": (
            "Hosted-side data only: account, metadata, and text. Training "
            "artifacts (adapters, fused models, GGUF) live on the Mac that "
            "trained them and were never uploaded (S26 data split)."
        ),
        "user": {
            "id": current_user.id,
            "email": current_user.email,
            "display_name": current_user.display_name,
            "created_at": _iso(current_user.created_at),
        },
        "datasets": [
            {
                "id": d.id,
                "name": d.name,
                "description": d.description,
                "source": d.source,
                "use_case_prompt": d.use_case_prompt,
                "visibility": d.visibility,
                "created_at": _iso(d.created_at),
                "updated_at": _iso(d.updated_at),
                "qa_pairs": [
                    {
                        "id": p.id,
                        "question": p.question,
                        "answer": p.answer,
                        "created_at": _iso(p.created_at),
                    }
                    for p in pairs_by_ds.get(d.id, [])
                ],
            }
            for d in datasets
        ],
        "training_runs": [
            {
                "id": r.id,
                "dataset_id": r.dataset_id,
                "base_model": r.base_model,
                "method": r.method,
                "iters": r.iters,
                "learning_rate": (
                    str(r.learning_rate) if r.learning_rate is not None else None
                ),
                "lora_rank": r.lora_rank,
                "lora_alpha": r.lora_alpha,
                "status": r.status,
                "error_message": r.error_message,
                "created_at": _iso(r.created_at),
                "completed_at": _iso(r.completed_at),
            }
            for r in runs
        ],
        "fine_tuned_models": [
            {
                "id": m.id,
                "training_run_id": m.training_run_id,
                "name": m.name,
                "base_model": m.base_model,
                "gguf_path": m.gguf_path,
                "format": m.format,
                "size_mb": m.size_mb,
                "status": m.status,
                "visibility": m.visibility,
                "created_at": _iso(m.created_at),
            }
            for m in models
        ],
        "chat_sessions": [
            {
                "id": s.id,
                "fine_tuned_model_id": s.fine_tuned_model_id,
                "title": s.title,
                "compare_model_a": s.compare_model_a,
                "compare_model_b": s.compare_model_b,
                "compare_ollama_model": getattr(s, "compare_ollama_model", None),
                "created_at": _iso(s.created_at),
                "messages": [
                    {
                        "id": m.id,
                        "role": m.role,
                        "model_label": m.model_label,
                        "content": m.content,
                        "status": m.status,
                        "rating": m.rating,
                        "created_at": _iso(m.created_at),
                    }
                    for m in msgs_by_s.get(s.id, [])
                ],
            }
            for s in sessions
        ],
        "bridge_permissions": [
            {
                "id": p.id,
                "name": p.name,
                "scopes": scopes_of(p.scopes),
                "status": p.status,
                "created_at": _iso(p.created_at),
                "last_seen_at": _iso(p.last_seen_at),
                "revoked_at": _iso(p.revoked_at),
            }
            for p in perms
        ],
        "device_artifacts": [
            {
                "id": a.id,
                "permission_id": a.permission_id,
                "device_run_id": a.device_run_id,
                "kind": a.kind,
                "name": a.name,
                "base_model": a.base_model,
                "size_bytes": a.size_bytes,
                "sha256": a.sha256,
                "device_path": a.device_path,
                "first_reported_at": _iso(a.first_reported_at),
                "last_seen_at": _iso(a.last_seen_at),
            }
            for a in artifacts
        ],
        "counts": {
            "datasets": len(datasets),
            "qa_pairs": len(pairs),
            "training_runs": len(runs),
            "fine_tuned_models": len(models),
            "chat_sessions": len(sessions),
            "chat_messages": len(messages),
            "bridge_permissions": len(perms),
            "device_artifacts": len(artifacts),
        },
    }
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d")
    return JSONResponse(
        content=payload,
        headers={
            "Content-Disposition": f'attachment; filename="llmtuner-export-{stamp}.json"'
        },
    )


@router.delete("/account", status_code=status.HTTP_204_NO_CONTENT)
def delete_account(
    body: AccountDelete,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Erase the account and every hosted row it owns: datasets + their QA
    pairs, training runs, fine-tuned model records, chat sessions + messages,
    bridge grants + artifact inventory, then the user. Two honest guards:
    service lanes cannot delete (their 'users' are shared lane identities,
    not a person's account), and local mode has no hosted account to delete
    — the data is already only on your Mac. The password is re-checked even
    though the JWT authorized this call: erasure is the one action a stolen
    token must not be able to perform alone."""
    if is_service_lane(current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Service lanes cannot delete accounts",
        )
    if settings.local_mode:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "Local mode has no hosted account to delete — your data "
                "already lives only on this Mac"
            ),
        )

    # Same S44-shaped throttle as the password rotation: only FAILED checks
    # burn the window, keyed per (peer, user); a success clears it.
    peer = request.client.host if request.client else "unknown-peer"
    key = f"delacct:{peer}|{current_user.id}"
    if not verify_password(body.password, current_user.hashed_password):
        allowed, retry_after = login_limiter.allow(
            key, settings.login_failed_limit_per_minute, 60.0
        )
        if not allowed:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many failed password attempts. Try again later.",
                headers={"Retry-After": str(int(retry_after))},
            )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Password is incorrect — the account was NOT deleted",
        )
    login_limiter.clear(key)

    uid = current_user.id
    ds_ids = [
        row[0]
        for row in db.query(Dataset.id).filter(Dataset.user_id == uid).all()
    ]
    s_ids = [
        row[0]
        for row in db.query(ChatSession.id).filter(ChatSession.user_id == uid).all()
    ]
    # Child-before-parent, exactly mirroring the ownership graph the export
    # above reads. Everything is scoped to THIS user's id sets — a foreign
    # row cannot be touched even by accident (pinned by test).
    if s_ids:
        db.query(ChatMessage).filter(ChatMessage.chat_session_id.in_(s_ids)).delete(
            synchronize_session=False
        )
    db.query(ChatSession).filter(ChatSession.user_id == uid).delete(
        synchronize_session=False
    )
    db.query(DeviceArtifact).filter(DeviceArtifact.user_id == uid).delete(
        synchronize_session=False
    )
    db.query(BridgePermission).filter(BridgePermission.user_id == uid).delete(
        synchronize_session=False
    )
    db.query(FineTunedModel).filter(FineTunedModel.user_id == uid).delete(
        synchronize_session=False
    )
    db.query(TrainingRun).filter(TrainingRun.user_id == uid).delete(
        synchronize_session=False
    )
    if ds_ids:
        db.query(QAPair).filter(QAPair.dataset_id.in_(ds_ids)).delete(
            synchronize_session=False
        )
    db.query(Dataset).filter(Dataset.user_id == uid).delete(synchronize_session=False)
    db.query(User).filter(User.id == uid).delete(synchronize_session=False)
    db.commit()
    return None
