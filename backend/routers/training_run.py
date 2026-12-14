import shutil

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from core import prune as cascade
from database import get_db
from models.dataset import Dataset
from models.qa_pair import QAPair
from models.training_run import TrainingRun
from models.user import User
from schemas.prune import PruneResult
from schemas.training_run import (
    ErrorExplanationOut,
    ExplainedEntryOut,
    ExplainLlmOut,
    LossPoint,
    TrainModelOut,
    TrainingRunCreate,
    TrainingRunHistoryOut,
    TrainingRunOut,
)
from core.security import get_current_user, is_service_lane
from training.explainer import _GENERIC, explain_error
from training.explainer_llm import explain_with_llm
from training.losses import read_losses
from training.models import CATALOG, DEFAULT_REPO, is_supported, normalize_repo, supported_list
from training.preflight import mlx_training_available
from training.runner import run_dir_for, run_training

router = APIRouter(prefix="/api/training-runs", tags=["training-runs"])

# S59: the train queue serializes per user. A run is "active" while it is
# queued or running; a second start for the same user answers 409 instead of
# launching a concurrent mlx_lm.lora that would fight the first for the GPU.
ACTIVE_STATUSES = ("queued", "running")


def _blocking_run(db: Session, user_id: int) -> TrainingRun | None:
    """The user's oldest active run, if any — the one a new POST collides with."""
    return (
        db.query(TrainingRun)
        .filter(TrainingRun.user_id == user_id, TrainingRun.status.in_(ACTIVE_STATUSES))
        .order_by(TrainingRun.created_at, TrainingRun.id)
        .first()
    )


def _queue_positions(db: Session) -> dict[int, int]:
    """run id -> 1-based FIFO position over ALL active runs (queued or running),
    ordered by creation. Computed per request from the active set, which is a
    handful of rows at this scale — no column, no migration."""
    rows = (
        db.query(TrainingRun.id)
        .filter(TrainingRun.status.in_(ACTIVE_STATUSES))
        .order_by(TrainingRun.created_at, TrainingRun.id)
        .all()
    )
    return {row[0]: i + 1 for i, row in enumerate(rows)}


def _run_out(run: TrainingRun, positions: dict[int, int]) -> TrainingRunOut:
    out = TrainingRunOut.model_validate(run)
    # Only a waiting run has a queue position; running/terminal rows report
    # None so clients never render a stale spot in line.
    if run.status == "queued":
        out.queue_position = positions.get(run.id)
    return out


@router.post("", response_model=TrainingRunOut, status_code=status.HTTP_201_CREATED)
def start_training_run(
    run_in: TrainingRunCreate,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    dataset = (
        db.query(Dataset)
        .filter(Dataset.id == run_in.dataset_id, Dataset.user_id == current_user.id)
        .first()
    )
    if dataset is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dataset not found")

    pair_count = db.query(QAPair).filter(QAPair.dataset_id == dataset.id).count()
    if pair_count == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Dataset has no QA pairs to train on",
        )

    # S103: the base model must come from the curated catalog
    # (backend/training/models.py). A typo'd or unsupported repo id would only
    # surface minutes later on the Mac as a download failure, and the fuse step
    # needs the bf16 twin this table is the single source for. Checked BEFORE
    # the 425 preflight: a bad model is the request's fault, not the
    # platform's. Empty/whitespace collapses to the default (honest, pinned).
    base_repo = normalize_repo(run_in.base_model)
    if not is_supported(base_repo):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Unknown base model '{base_repo}'. Pick one from the catalog: "
                f"{supported_list()}."
            ),
        )

    # 425 preflight (#42): on a non-Mac backend training can never succeed, so
    # answer plainly instead of queueing a doomed run.
    ok, reason = mlx_training_available()
    if not ok:
        raise HTTPException(status_code=425, detail=reason)

    # S59: one active run per user — serialize instead of oversubscribing
    # the single MLX engine. The client can poll that run for status.
    blocker = _blocking_run(db, current_user.id)
    if blocker is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"A training run is already in progress (run {blocker.id}, "
                f"status {blocker.status}). Runs are serialized per user — "
                "wait for it to finish, then start another."
            ),
        )

    run = TrainingRun(
        user_id=current_user.id,
        dataset_id=run_in.dataset_id,
        base_model=base_repo,  # S103: the normalized (defaulted) catalog repo
        method=run_in.method,
        iters=run_in.iters,
        learning_rate=run_in.learning_rate,
        lora_rank=run_in.lora_rank,
        lora_alpha=run_in.lora_alpha,
        status="queued",
    )
    db.add(run)
    db.commit()
    db.refresh(run)

    background_tasks.add_task(run_training, run.id)
    return _run_out(run, _queue_positions(db))


@router.get("", response_model=list[TrainingRunOut])
def list_training_runs(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    runs = (
        db.query(TrainingRun)
        .filter(TrainingRun.user_id == current_user.id)
        .order_by(TrainingRun.created_at.desc())
        .all()
    )
    # S59: one position pass over the active set, then stamp each row.
    positions = _queue_positions(db)
    return [_run_out(run, positions) for run in runs]


@router.get("/history", response_model=list[TrainingRunHistoryOut])
def list_run_history(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # S35 (#36): run history 1. Declared BEFORE /{run_id} so "history" is not
    # swallowed by the int path param (which would 422 instead of matching).
    # One row per run, newest first, owner-scoped — the history page's data.
    rows = (
        db.query(TrainingRun, Dataset.name)
        .outerjoin(Dataset, Dataset.id == TrainingRun.dataset_id)
        .filter(TrainingRun.user_id == current_user.id)
        .order_by(TrainingRun.created_at.desc(), TrainingRun.id.desc())
        .all()
    )
    history = []
    for run, dataset_name in rows:
        # Final loss = last parsed point of the run's train.log (S11 parser).
        # Queued/running runs with no log yet report None, not 0.
        points = read_losses(run.id)
        history.append(
            TrainingRunHistoryOut(
                id=run.id,
                dataset_id=run.dataset_id,
                dataset_name=dataset_name or "(deleted dataset)",
                base_model=run.base_model,
                method=run.method,
                iters=run.iters,
                status=run.status,
                final_loss=points[-1]["loss"] if points else None,
                created_at=run.created_at,
                completed_at=run.completed_at,
            )
        )
    return history


@router.get("/models", response_model=list[TrainModelOut])
def list_train_models(
    current_user: User = Depends(get_current_user),
):
    # S103 (ROADMAP "Additional small model families beyond Llama"): the
    # trainable base-model catalog. Declared BEFORE /{run_id} for the same
    # path-param reason as /history. Static config — one source of truth in
    # training/models.py, existence-smoked against the HuggingFace API at
    # build time — so no DB read, no user state, nothing owner-scoped; the
    # auth gate is the house S8 shape (reads stay available, the payload is
    # public-safe product info). fuse_base deliberately NOT echoed: the UI
    # selects by repo and export.py reads the same table.
    return [
        TrainModelOut(
            repo=m["repo"],
            label=m["label"],
            family=m["family"],
            params=m["params"],
            approx_disk_mb=m["approx_disk_mb"],
            note=m["note"],
            is_default=m["repo"] == DEFAULT_REPO,
        )
        for m in CATALOG
    ]


@router.get("/{run_id}", response_model=TrainingRunOut)
def read_training_run(
    run_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    run = (
        db.query(TrainingRun)
        .filter(TrainingRun.id == run_id, TrainingRun.user_id == current_user.id)
        .first()
    )
    if run is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Training run not found")
    return _run_out(run, _queue_positions(db))


@router.get("/{run_id}/losses", response_model=list[LossPoint])
def read_run_losses(
    run_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # S11 (issue #4): live loss curve. The Train page polls this every few
    # seconds; train.log is streamed by the runner, so points appear while
    # the run is still going. No log yet (queued/older runs) -> empty list.
    run = (
        db.query(TrainingRun)
        .filter(TrainingRun.id == run_id, TrainingRun.user_id == current_user.id)
        .first()
    )
    if run is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Training run not found")
    return read_losses(run.id)


@router.get("/{run_id}/explain", response_model=list[ErrorExplanationOut])
def read_run_explain(
    run_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # S29 (issue #33): map the failed run's persisted error text (#42/#46) to
    # human cause + fix entries. Empty list while a run never failed; generic
    # fallback for unrecognized strings — the UI always gets something back.
    run = (
        db.query(TrainingRun)
        .filter(TrainingRun.id == run_id, TrainingRun.user_id == current_user.id)
        .first()
    )
    if run is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Training run not found")
    return [e.as_dict() for e in explain_error(run.error_message or "")]


@router.post("/{run_id}/explain-llm", response_model=ExplainLlmOut)
def explain_run_with_llm(
    run_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # S96 (ROADMAP "Training error explainer"): explicit user action — "Ask
    # AI" on a failed run card. The GET /explain contract above stays pure
    # rules (fast, free, offline); THIS endpoint is the only path that spends
    # a hosted call, and it merges: deterministic rule entries first, the
    # model's reading after, deduped by title. Never 500s on provider
    # failure — the degraded shape carries llm_used=False + the error line.
    run = (
        db.query(TrainingRun)
        .filter(TrainingRun.id == run_id, TrainingRun.user_id == current_user.id)
        .first()
    )
    if run is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Training run not found")
    error_text = run.error_message or ""
    if not error_text.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This run recorded no error text to explain",
        )

    rules = explain_error(error_text)
    llm = explain_with_llm(run.id, error_text)

    entries: list[ExplainedEntryOut] = []
    seen: set[str] = set()
    for e in rules:
        # When the model actually answered, the generic "copy this to issue
        # #33" fallback is noise — drop it, keep the specific rules.
        if llm["llm_used"] and e.title == _GENERIC.title:
            continue
        if e.title.lower() not in seen:
            seen.add(e.title.lower())
            entries.append(ExplainedEntryOut(**e.as_dict(), source="rule"))
    for e in llm["entries"]:
        if e["title"].lower() not in seen:
            seen.add(e["title"].lower())
            entries.append(ExplainedEntryOut(**e, source="llm"))
    return ExplainLlmOut(
        entries=entries, llm_used=llm["llm_used"], cached=llm["cached"], error=llm["error"]
    )


@router.delete("/{run_id}", response_model=PruneResult)
def prune_training_run(
    run_id: int,
    dry_run: bool = Query(
        False, description="compute the cascade counts without deleting anything"
    ),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # S107 (Prune the shelf): forget a finished run's record — and honestly
    # take with it everything that only existed because of it. Datasets stay
    # (they predate the run and cost the user effort); anything downstream of
    # the run (its fused model record, the compare sessions anchored on that
    # model, their transcripts) goes, reported through the same S56 dry_run
    # preview the UI uses to confirm every cascade before it happens.
    #
    # S8 lane gate, BEFORE the lookup (S72 pinned this ordering): lanes may
    # read/create/queue, never prune the catalog. A 403 on a nonexistent id
    # is the gate speaking, not the row.
    if is_service_lane(current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Service lanes cannot delete training runs",
        )
    run = (
        db.query(TrainingRun)
        .filter(TrainingRun.id == run_id, TrainingRun.user_id == current_user.id)
        .first()
    )
    if run is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Training run not found")

    # Only terminal runs prune. Deleting an active row would strand the
    # background task that still writes status/error onto it (and S59's
    # per-user serialization counts on queued/running rows existing); wait
    # for the run to finish, then prune the shelf like any other.
    if run.status in ACTIVE_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Run {run.id} is {run.status} — only finished or failed runs "
                "can be pruned. Wait for it to end."
            ),
        )

    model_rows = cascade.models_of_run(db, run.id)
    model_ids = [m.id for m in model_rows]
    session_ids = cascade.sessions_for_models(db, model_ids)
    if dry_run:
        # Zero writes, identical numbers (S56 rule).
        messages = cascade.count_messages(db, session_ids)
        workspace = "present" if run_dir_for(run.id).exists() else "absent"
        return PruneResult(
            kind="training_run", id=run.id, dry_run=True,
            models_deleted=len(model_rows), sessions_deleted=len(session_ids),
            messages_deleted=messages, workspace=workspace,
        )

    messages = cascade.delete_messages(db, session_ids)
    cascade.delete_sessions(db, session_ids)
    for model in model_rows:
        db.delete(model)
    db.delete(run)
    db.commit()

    # The per-run workspace (data/, adapters/, train.log) lives only on the
    # machine that trained — on the hosted box this dir simply does not
    # exist (S26). Best-effort: the record is already gone, and an undeletable
    # folder is reported, never hidden ("failed" keeps disk truth visible).
    workspace_path = run_dir_for(run.id)
    if not workspace_path.exists():
        workspace = "absent"
    else:
        try:
            shutil.rmtree(workspace_path)
            workspace = "removed"
        except OSError:
            workspace = "failed"

    return PruneResult(
        kind="training_run", id=run.id, dry_run=False,
        models_deleted=len(model_rows), sessions_deleted=len(session_ids),
        messages_deleted=messages, workspace=workspace,
    )