"""S107: shared cascade-prune helpers for the shelf clear-out.

Three endpoints can forget a row and everything hanging off it, and two of
them (training run, fine-tuned model) walk the SAME chain:

    training run -> fused model record -> compare sessions -> messages

One implementation keeps their counts honest and identical (the S62/S67
no-drift lesson), and the dry_run half lets the UI preview every action
with exactly the numbers the real run will report (the S56 pattern: "compute
identical numbers without writing — the UI previews every action through
it").

Deletion order is always children-first so no statement ever leaves a
dangling reference mid-transaction, and every IN() list is chunked at 500
ids (the S56 SQLite bind-variable-cap lesson; the sessions of a pruned
model are few, but "few" is a scale assumption, not a contract).
"""

from sqlalchemy.orm import Session

from models.chat_message import ChatMessage
from models.chat_session import ChatSession
from models.fine_tuned_model import FineTunedModel

_CHUNK = 500


def _chunks(seq):
    seq = list(seq)
    for i in range(0, len(seq), _CHUNK):
        yield seq[i:i + _CHUNK]


def models_of_run(db: Session, run_id: int) -> list[FineTunedModel]:
    # training_run_id is UNIQUE on fine_tuned_models, so this is 0 or 1 rows
    # today — a list keeps the helper honest if provenance ever fans out.
    return (
        db.query(FineTunedModel)
        .filter(FineTunedModel.training_run_id == run_id)
        .all()
    )


def sessions_for_models(db: Session, model_ids: list[int]) -> list[int]:
    """Compare-session ids anchored on any of these models. Sessions are
    only ever created against a model the caller owns (routers/chat.py
    pins that), so a pruned model's sessions are by construction its
    owner's — no cross-user rows can join the chain."""
    ids: list[int] = []
    for chunk in _chunks(model_ids):
        rows = (
            db.query(ChatSession.id)
            .filter(ChatSession.fine_tuned_model_id.in_(chunk))
            .all()
        )
        ids.extend(r[0] for r in rows)
    return ids


def count_messages(db: Session, session_ids: list[int]) -> int:
    """Read-only count — the dry_run half of every cascade."""
    total = 0
    for chunk in _chunks(session_ids):
        total += (
            db.query(ChatMessage)
            .filter(ChatMessage.chat_session_id.in_(chunk))
            .count()
        )
    return total


def delete_messages(db: Session, session_ids: list[int]) -> int:
    deleted = 0
    for chunk in _chunks(session_ids):
        deleted += (
            db.query(ChatMessage)
            .filter(ChatMessage.chat_session_id.in_(chunk))
            .delete(synchronize_session=False)
        )
    return deleted


def delete_sessions(db: Session, session_ids: list[int]) -> int:
    deleted = 0
    for chunk in _chunks(session_ids):
        deleted += (
            db.query(ChatSession)
            .filter(ChatSession.id.in_(chunk))
            .delete(synchronize_session=False)
        )
    return deleted
