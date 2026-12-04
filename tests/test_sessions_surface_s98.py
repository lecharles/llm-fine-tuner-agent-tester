"""S98 regressions: compare session surface — the per-session model choice
the backend has stored since S13, now actually listable and countable.

Covers the self-drafted slice (ROADMAP "Compare chat depth: per-session
model choice surfaced in the UI"):
- GET /api/chat-sessions returns newest-first, each row carrying the picks
  the session ACTUALLY used (compare_model_a/b/ollama) so the web UI can
  resume a compare instead of orphaning it on reload;
- message_count is computed per list call by ONE grouped query (no N+1) and
  counts every persisted row of the session, S75 error rows included — it
  is a message total, not a score (the S58 board keeps its own rules);
- the list is strictly owner-scoped: a foreign session never appears and a
  foreign user's messages never ride into anyone's count;
- create responses report message_count 0 honestly (a brand-new session
  has no messages — the field is only populated by the list endpoint);
- the endpoint is mounted on the REAL app (S74 lesson: fixture-mounted
  tests hide mount bugs, so the assertion rides main.app's openapi).

All hermetic: in-memory SQLite, fan_out's chat_completion seam faked, no
network, no mlx_lm.server.
"""

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from api_agents.chat import compare as compare_module
from core.security import get_current_user
from database import get_db
from models.fine_tuned_model import FineTunedModel
from models.user import User
from routers import chat as chat_module

BASE_MODEL = "Llama-3.2-1B"


class _Env:
    """Client + seams + swappable principal (owner-scope probes switch it)."""

    def __init__(self, client, calls, failing, principal, user, other, ft, ft_other):
        self.client = client
        self.calls = calls
        self.failing = failing
        self.principal = principal  # {"user": ...} — the fake auth identity
        self.user = user
        self.other = other
        self.ft = ft
        self.ft_other = ft_other

    def create(self, ft=None, **kw):
        body = {"fine_tuned_model_id": (ft or self.ft).id}
        body.update(kw)
        resp = self.client.post("/api/chat-sessions", json=body)
        assert resp.status_code == 201, resp.text
        return resp.json()

    def send(self, session_id, content):
        resp = self.client.post(
            f"/api/chat-sessions/{session_id}/messages", json={"content": content}
        )
        assert resp.status_code == 201, resp.text
        return resp.json()

    def list(self):
        resp = self.client.get("/api/chat-sessions")
        assert resp.status_code == 200, resp.text
        return resp.json()


@pytest.fixture()
def env(in_memory_db, monkeypatch):
    user = User(email="s98@mail.lmt-pytest.dev", hashed_password="x", display_name="S98")
    other = User(email="s98b@mail.lmt-pytest.dev", hashed_password="x", display_name="S98B")
    in_memory_db.add_all([user, other])
    in_memory_db.commit()
    in_memory_db.refresh(user)
    in_memory_db.refresh(other)

    ft = FineTunedModel(
        user_id=user.id, training_run_id=1, name="s98-model",
        base_model=BASE_MODEL, gguf_path="/fake/fused_model",
    )
    ft_other = FineTunedModel(
        user_id=other.id, training_run_id=2, name="s98-other-model",
        base_model=BASE_MODEL, gguf_path="/fake/other_fused",
    )
    in_memory_db.add_all([ft, ft_other])
    in_memory_db.commit()
    in_memory_db.refresh(ft)
    in_memory_db.refresh(ft_other)

    calls = []
    failing = set()

    def fake_chat_completion(base_url, api_key, model, messages):
        calls.append({"model": model, "messages": messages})
        if model in failing:
            raise RuntimeError(f"provider down for {model}")
        return f"answer from {model}"

    monkeypatch.setattr(compare_module, "chat_completion", fake_chat_completion)
    monkeypatch.setattr(chat_module, "ensure_local_servers", lambda fused, base: {})

    principal = {"user": user}
    app = FastAPI()
    app.include_router(chat_module.router)
    app.dependency_overrides[get_db] = lambda: in_memory_db
    app.dependency_overrides[get_current_user] = lambda: principal["user"]

    with TestClient(app) as client:
        yield _Env(client, calls, failing, principal, user, other, ft, ft_other)


def test_create_reports_stored_picks_and_zero_count(env):
    s = env.create(
        compare_model_a="gpt-4o",
        compare_model_b="claude-sonnet-5",
        compare_ollama_model="llama3.2:3b",
    )
    # The picks ride the create response exactly as stored — the UI's
    # session line renders from THIS row, not from picker state.
    assert s["compare_model_a"] == "gpt-4o"
    assert s["compare_model_b"] == "claude-sonnet-5"
    assert s["compare_ollama_model"] == "llama3.2:3b"
    # Honest default: only the list endpoint computes counts, and a brand
    # new session has zero messages at create time.
    assert s["message_count"] == 0


def test_list_is_newest_first_and_surfaces_stored_picks(env):
    a = env.create(compare_model_a="gpt-4o-mini", compare_model_b="claude-opus-4-8")
    b = env.create(compare_model_a="gpt-4o", compare_model_b="claude-sonnet-5")
    c = env.create(compare_model_a="gpt-4o-mini", compare_model_b="claude-opus-4-8",
                   compare_ollama_model="qwen2.5:7b")

    rows = env.list()
    # Newest-first: the resume strip shows TODAY's compare first. Explicit
    # order_by — sqlite rowid luck is not a contract.
    assert [r["id"] for r in rows] == [c["id"], b["id"], a["id"]]
    # Every row carries the picks the session used (the ROADMAP surface).
    by_id = {r["id"]: r for r in rows}
    assert by_id[a["id"]]["compare_model_a"] == "gpt-4o-mini"
    assert by_id[b["id"]]["compare_model_a"] == "gpt-4o"
    assert by_id[b["id"]]["compare_model_b"] == "claude-sonnet-5"
    assert by_id[b["id"]]["compare_ollama_model"] is None
    assert by_id[c["id"]]["compare_ollama_model"] == "qwen2.5:7b"


def test_message_count_tracks_persisted_turns_including_error_rows(env):
    s = env.create()
    rows = env.list()
    assert rows[0]["message_count"] == 0  # created, never used

    env.send(s["id"], "first")
    # One turn = 1 user row + 4 column replies (fine_tuned, vanilla, openai,
    # anthropic) = 5 persisted messages.
    assert env.list()[0]["message_count"] == 5

    env.failing.add("gpt-4o-mini")  # openai column now fails -> S75 error row
    env.send(s["id"], "second")
    # Still 1 + 4 rows per turn: a failed column PERSISTS (S75), so the
    # honest total counts it. message_count is a message total, not a
    # leaderboard — /scores keeps excluding error rows from its own math.
    assert env.list()[0]["message_count"] == 10


def test_list_is_owner_scoped_rows_and_counts_never_leak(env):
    mine = env.create()
    env.send(mine["id"], "hello from A")

    # Switch principal to user B: B sees only B's world, even with a session
    # of their own on top of it.
    env.principal["user"] = env.other
    theirs = env.create(ft=env.ft_other)
    env.send(theirs["id"], "hello from B")
    rows = env.list()
    assert [r["id"] for r in rows] == [theirs["id"]]
    assert rows[0]["message_count"] == 5

    # Back to A: B's session is invisible, and B's messages did NOT ride
    # into A's count (the grouped query only spans the listed ids).
    env.principal["user"] = env.user
    rows = env.list()
    ids = [r["id"] for r in rows]
    assert theirs["id"] not in ids
    assert ids == [mine["id"]]
    assert rows[0]["message_count"] == 5


def test_empty_list_is_empty_array_not_error(env):
    env.principal["user"] = env.other
    assert env.list() == []  # a fresh account resumes nothing — clean shape


def test_endpoint_mounted_on_real_app():
    """S74 lesson: fixture-mounted tests hide mount bugs. The REAL app (and
    the same openapi-flattening the month-close census uses — this FastAPI
    keeps _IncludedRouter wrappers, direct route.path reading misses them)
    must actually serve the list route the new UI depends on."""
    import main

    assert "/api/chat-sessions" in main.app.openapi()["paths"]
