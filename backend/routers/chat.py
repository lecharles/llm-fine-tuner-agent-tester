from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from database import get_db
from core import prune as cascade
from models.chat_session import ChatSession
from models.chat_message import ChatMessage
from models.fine_tuned_model import FineTunedModel
from models.user import User
from schemas.chat import (
    ChatSessionCreate,
    ChatSessionOut,
    ChatMessageCreate,
    ChatMessageOut,
    ChatTurnOut,
    ColumnScore,
    RatingUpdate,
    SessionScores,
)
from schemas.prune import PruneResult
from core.security import get_current_user
from api_agents import (
    hosted_backends,
    local_backends,
    ollama_backend,
    fan_out,
    installed_ollama_models,
)
from api_agents.chat.local_server import ensure_local_servers

router = APIRouter(prefix="/api/chat-sessions", tags=["chat"])

# Small companion router so the compare picker list lives on its own prefix
# and never collides with the /{session_id} int paths below.
picker_router = APIRouter(prefix="/api/compare", tags=["compare"])

# Compare fairness: every column answers under a shared length cap so the
# fine-tuned model isn't compared against 500-word hosted essays. Applies to
# all four backends (two local Llamas + two hosted). Tune here, one place.
ANSWER_CAP = (
    "Keep every answer under 150 words. Use short paragraphs with line breaks. "
    "Be direct and skip preamble and filler."
)

# S99: context-window management for long compares. Sessions are durable
# (S98) — nothing bounded how much of a stored conversation got replayed:
# every send re-sent the FULL history, so a long session eventually crossed
# the two local Llamas' window (mlx_lm.server defaults are small) and the
# model either errored or answered a conversation that no longer matched
# the transcript. The cap makes the trade explicit: replay keeps the system
# line plus the NEWEST CONTEXT_MAX_TURNS stored turns, then keeps only as
# many of those as fit in CONTEXT_CHAR_BUDGET (~4 chars/token heuristic:
# 12k chars ≈ 3k tokens, leaving answer headroom inside a 4k window). The
# newest stored turn is never dropped — an out-of-budget history beats an
# empty one. Dropped turns stay in the DB and in the transcript; only the
# replay trims, and the turn response reports it (context_trim) so the UI
# can say so honestly instead of gaslighting the user.
CONTEXT_MAX_TURNS = 8
CONTEXT_CHAR_BUDGET = 12_000


def _trim_history(history: list[dict]) -> tuple[list[dict], int]:
    """Cap a rebuilt column history to its newest stored turns.

    Shape contract (see send_message): history[0] is the system line, the
    last entry is the brand-new user turn, and between them sit the stored
    turns in id order — each turn one user entry optionally followed by
    that column's own assistant reply (S75 error rows never make it in).

    Returns (kept_history, dropped_turn_count). Oldest turns go first: the
    turn cap, then the char budget. At least one stored turn survives
    whenever any existed. A history with nothing stored is returned
    untouched (zero-copy fast path for first turns and short chats)."""
    middle = history[1:-1]
    if not middle:
        return history, 0

    # Group into turns: a user entry opens a group; an assistant entry (that
    # column's own reply) joins it. A stray leading assistant could never be
    # produced by the writer (user rows always land first), but the grouping
    # is defensive anyway: it would open its own group rather than orphan.
    groups: list[list[dict]] = []
    for entry in middle:
        if entry["role"] == "user" or not groups:
            groups.append([entry])
        else:
            groups[-1].append(entry)

    system, new_user = history[0], history[-1]
    dropped = 0
    if len(groups) > CONTEXT_MAX_TURNS:
        dropped = len(groups) - CONTEXT_MAX_TURNS
        groups = groups[-CONTEXT_MAX_TURNS:]

    def _replay_chars() -> int:
        return (
            len(system["content"])
            + len(new_user["content"])
            + sum(len(e["content"]) for g in groups for e in g)
        )

    while len(groups) > 1 and _replay_chars() > CONTEXT_CHAR_BUDGET:
        groups.pop(0)
        dropped += 1

    if not dropped:
        return history, 0
    kept = [system] + [e for g in groups for e in g] + [new_user]
    return kept, dropped


@picker_router.get("/ollama-models")
def list_ollama_models(current_user: User = Depends(get_current_user)):
    """Installed Ollama models for the optional compare column (S13, #15).
    Auth'd like every other route; an empty list means Ollama is unreachable
    or has nothing pulled, and the UI simply offers no optional column."""
    return {"models": installed_ollama_models()}


@router.post("", response_model=ChatSessionOut, status_code=status.HTTP_201_CREATED)
def create_chat_session(
    session_in: ChatSessionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # The pinned fine-tuned model must be one the caller owns. A 404 (not 403)
    # keeps other users' models invisible.
    model = (
        db.query(FineTunedModel)
        .filter(
            FineTunedModel.id == session_in.fine_tuned_model_id,
            FineTunedModel.user_id == current_user.id,
        )
        .first()
    )
    if model is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Fine-tuned model not found"
        )

    session = ChatSession(
        user_id=current_user.id,
        fine_tuned_model_id=session_in.fine_tuned_model_id,
        title=session_in.title,
        compare_model_a=session_in.compare_model_a,
        compare_model_b=session_in.compare_model_b,
        compare_ollama_model=session_in.compare_ollama_model,
    )
    db.add(session)
    db.commit()
    db.refresh(session)
    return session


@router.get("", response_model=list[ChatSessionOut])
def list_chat_sessions(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """S98: the compare history, newest-first, each row carrying the model
    picks the session actually used (already stored since S13 — this endpoint
    is how the UI surfaces them) plus a message_count.

    The count is ONE grouped query over the listed ids, not a query per row;
    sessions owned by others are never counted (nor even listed) — the S31
    owner-scoping rule, same as every other list in this app."""
    sessions = (
        db.query(ChatSession)
        .filter(ChatSession.user_id == current_user.id)
        .order_by(ChatSession.id.desc())
        .all()
    )
    counts: dict[int, int] = {}
    if sessions:
        rows = (
            db.query(ChatMessage.chat_session_id, func.count(ChatMessage.id))
            .filter(ChatMessage.chat_session_id.in_([s.id for s in sessions]))
            .group_by(ChatMessage.chat_session_id)
            .all()
        )
        counts = dict(rows)
    out = []
    for s in sessions:
        item = ChatSessionOut.model_validate(s)
        item.message_count = counts.get(s.id, 0)
        out.append(item)
    return out


@router.get("/{session_id}", response_model=ChatSessionOut)
def read_chat_session(
    session_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    session = (
        db.query(ChatSession)
        .filter(ChatSession.id == session_id, ChatSession.user_id == current_user.id)
        .first()
    )
    if session is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Chat session not found"
        )
    return session


@router.post(
    "/{session_id}/messages",
    response_model=ChatTurnOut,
    status_code=status.HTTP_201_CREATED,
)
def send_message(
    session_id: int,
    body: ChatMessageCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    session = (
        db.query(ChatSession)
        .filter(ChatSession.id == session_id, ChatSession.user_id == current_user.id)
        .first()
    )
    if session is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Chat session not found"
        )

    ft = session.fine_tuned_model  # the pinned model, via the relationship

    # The two local columns are separate mlx_lm.server processes. Nothing else
    # in the stack starts them, so bring them up on demand before fanning out:
    # first send pays the model-load cost, later sends reuse the warm servers.
    fused_path = ft.gguf_path or f"_training_runs/{ft.training_run_id}/fused_model"
    startup_errors = ensure_local_servers(fused_path, ft.base_model)

    # Four columns by default: the two local Llamas derived from the pinned
    # model (its fused model served on 8081, its untuned base on 8082), plus
    # the two hosted models chosen on the session. With compare_ollama_model
    # set (S13, #15) a fifth column fans out to that installed Ollama model.
    backends = local_backends(
        fused_path, ft.base_model
    ) + hosted_backends(session.compare_model_a, session.compare_model_b)
    if session.compare_ollama_model:
        backends.append(ollama_backend(session.compare_ollama_model))

    # Multi-turn: rebuild each column's own conversation from the stored messages,
    # then append the new user turn. Each column sees the shared user turns plus
    # only its own prior replies, so the four conversations stay independent.
    prior = (
        db.query(ChatMessage)
        .filter(ChatMessage.chat_session_id == session.id)
        .order_by(ChatMessage.id)
        .all()
    )
    histories = {}
    context_trim: dict[str, int] = {}
    for backend in backends:
        history = [{"role": "system", "content": ANSWER_CAP}]
        for msg in prior:
            if msg.role == "user":
                history.append({"role": "user", "content": msg.content})
            elif msg.model_label == backend.label and msg.status != "error":
                # S75: persisted error rows show in the transcript but must
                # never replay into the model's own context.
                history.append({"role": "assistant", "content": msg.content})
        history.append({"role": "user", "content": body.content})
        # S99: cap the replay before it leaves — the DB keeps the whole
        # conversation; the model only sees its recent window of it.
        history, dropped = _trim_history(history)
        if dropped:
            context_trim[backend.label] = dropped
        histories[backend.label] = history
    replies = fan_out(backends, histories)

    # Surface every column that could not answer: a startup failure carries
    # more context than the downstream connection error, so it wins.
    errors: dict[str, str] = {k: v for k, v in startup_errors.items() if v}

    # Persist the user turn, then each column's reply. fan_out isolates
    # failures, so the columns that answered always land. S75: a column that
    # failed no longer vanishes — it lands as a status="error" row carrying
    # the same reason the live errors map shows, so the transcript survives a
    # reload (and the errors map itself stays unchanged for live callers).
    created = [ChatMessage(chat_session_id=session.id, role="user", content=body.content)]
    for reply in replies:
        if reply.content is not None:
            created.append(
                ChatMessage(
                    chat_session_id=session.id,
                    role="assistant",
                    model_label=reply.label,
                    content=reply.content,
                )
            )
        else:
            reason = errors.get(reply.label) or reply.error or "no reply"
            errors.setdefault(reply.label, reason)
            created.append(
                ChatMessage(
                    chat_session_id=session.id,
                    role="assistant",
                    model_label=reply.label,
                    content=reason,
                    status="error",
                )
            )

    db.add_all(created)
    db.commit()
    for obj in created:
        db.refresh(obj)

    return {"messages": created, "errors": errors, "context_trim": context_trim}


@router.get("/{session_id}/messages", response_model=list[ChatMessageOut])
def list_messages(
    session_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    session = (
        db.query(ChatSession)
        .filter(ChatSession.id == session_id, ChatSession.user_id == current_user.id)
        .first()
    )
    if session is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Chat session not found"
        )

    return (
        db.query(ChatMessage)
        .filter(ChatMessage.chat_session_id == session.id)
        .order_by(ChatMessage.id)
        .all()
    )


def _owned_session(db: Session, session_id: int, current_user: User) -> ChatSession:
    """Fetch a session or 404. A foreign session reads as missing — the S31
    no-leak rule, same shape as every other owner-only query in this router."""
    session = (
        db.query(ChatSession)
        .filter(ChatSession.id == session_id, ChatSession.user_id == current_user.id)
        .first()
    )
    if session is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Chat session not found"
        )
    return session


@router.put(
    "/{session_id}/messages/{message_id}/rating", response_model=ChatMessageOut
)
def set_message_rating(
    session_id: int,
    message_id: int,
    body: RatingUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """S58: thumbs a single compare reply. 1 = 👍, -1 = 👎, null = clear.

    Only the session owner can rate (404 otherwise, no-leak), and only an
    ANSWERED assistant row is rateable: user turns 400, and S75 error rows 400
    too — scoring a column's connection failure is not feedback about the
    model's answer. Re-rating the same thumb value is a no-op; null clears."""
    session = _owned_session(db, session_id, current_user)
    message = (
        db.query(ChatMessage)
        .filter(
            ChatMessage.id == message_id,
            ChatMessage.chat_session_id == session.id,
        )
        .first()
    )
    if message is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Message not found"
        )
    if message.role != "assistant" or message.model_label is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only model replies can be rated",
        )
    if message.status == "error":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Failed columns cannot be rated (the reply never happened)",
        )
    message.rating = body.rating
    db.commit()
    db.refresh(message)
    return message


@router.get("/{session_id}/scores", response_model=SessionScores)
def session_scores(
    session_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """S58: the session leaderboard — thumbs per column, ranked best-first.

    Built by one pass over the session's answered assistant rows (S75 error
    rows excluded from BOTH replies and rating counts, so a column that kept
    failing is never punished with phantom thumbs-downs it never received).
    Columns that replied but were never rated still appear with net 0 — the
    board should show every live column, not only the judged ones."""
    session = _owned_session(db, session_id, current_user)
    rows = (
        db.query(ChatMessage)
        .filter(
            ChatMessage.chat_session_id == session.id,
            ChatMessage.role == "assistant",
            ChatMessage.model_label.isnot(None),
        )
        .all()
    )
    tally: dict[str, ColumnScore] = {}
    for row in rows:
        entry = tally.setdefault(
            row.model_label,
            ColumnScore(label=row.model_label, up=0, down=0, net=0, replies=0, rated=0),
        )
        if row.status == "error":
            continue  # never an answer: not a reply, not rateable, not scored
        entry.replies += 1
        if row.rating == 1:
            entry.up += 1
            entry.rated += 1
        elif row.rating == -1:
            entry.down += 1
            entry.rated += 1
        entry.net = entry.up - entry.down
    ranked = sorted(
        tally.values(), key=lambda s: (-s.net, -s.up, s.label)
    )
    return SessionScores(
        session_id=session.id,
        total_rated=sum(s.rated for s in ranked),
        scores=ranked,
    )


@router.delete("/{session_id}", response_model=PruneResult)
def prune_chat_session(
    session_id: int,
    dry_run: bool = Query(
        False, description="count the transcript without deleting anything"
    ),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # S107 (Prune the shelf): forget one compare — session row and its whole
    # transcript (user turns, replies, and the S75 persisted error rows ride
    # with their session; the S58 ratings die with the messages they scored).
    # Deliberately NOT lane-gated: a compare session is operational scratch
    # — lanes legitimately create and clear their own test conversations
    # (same class as QAPair rows, routers/qa_pair.py), unlike datasets,
    # runs and models, which are the owner's durable shelf and 403 lanes.
    # _owned_session already answers a foreign id with the S31 404-no-leak
    # wording, byte-identical to the ghost id.
    session = _owned_session(db, session_id, current_user)
    if dry_run:
        return PruneResult(
            kind="chat_session", id=session.id, dry_run=True,
            models_deleted=0, sessions_deleted=1,
            messages_deleted=cascade.count_messages(db, [session.id]),
            workspace=None,
        )
    messages = cascade.delete_messages(db, [session.id])
    db.delete(session)
    db.commit()
    return PruneResult(
        kind="chat_session", id=session_id, dry_run=False,
        models_deleted=0, sessions_deleted=1,
        messages_deleted=messages, workspace=None,
    )