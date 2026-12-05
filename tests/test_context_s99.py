"""S99 regressions: compare depth — context-window management.

Covers the self-drafted slice (ROADMAP "Compare chat depth: ... context-window
management is the remaining refinement"):
- the replayed history per column is capped to the newest CONTEXT_MAX_TURNS
  stored turns, then to CONTEXT_CHAR_BUDGET chars, oldest dropped first;
- the newest stored turn NEVER drops (a big context beats an empty one) and
  the system line always rides;
- the database transcript is untouched by trimming — everything still persists
  and comes back from GET /messages;
- the turn response reports context_trim per column ({} when nothing moved);
- S75's rule survives the trim: error rows stay out of the replay and out of
  the counted window;
- the real main.app surface (S74 rule 5): the field exists in the live
  openapi schema of the mounted route.

All hermetic: in-memory SQLite, the chat_completion seam faked, no network,
no mlx_lm.server.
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
LABELS = {"fine_tuned", "vanilla", "openai", "anthropic"}


class _Env:
    def __init__(self, client, calls, failing, ft_id):
        self.client = client
        self.calls = calls       # chat_completion seam log: {"model", "messages"}
        self.failing = failing   # model names that raise right now
        self.ft_id = ft_id      # the owned fine-tuned model (for a 2nd session)


def _histories_for(env, model):
    """The messages lists the fake was called with for one model."""
    return [c["messages"] for c in env.calls if c["model"] == model]


def _last_history(env, model):
    hs = _histories_for(env, model)
    assert hs, f"no calls recorded for {model}"
    return hs[-1]


@pytest.fixture()
def env(in_memory_db, monkeypatch):
    user = User(email="s99@mail.lmt-pytest.dev", hashed_password="x", display_name="S99")
    in_memory_db.add(user)
    in_memory_db.commit()
    in_memory_db.refresh(user)

    ft = FineTunedModel(
        user_id=user.id,
        training_run_id=1,
        name="s99-model",
        base_model=BASE_MODEL,
        gguf_path="/fake/fused_model",
    )
    in_memory_db.add(ft)
    in_memory_db.commit()
    in_memory_db.refresh(ft)

    calls = []
    failing = set()

    def fake_chat_completion(base_url, api_key, model, messages):
        calls.append({"model": model, "messages": messages})
        if model in failing:
            raise RuntimeError(f"provider down for {model}")
        return f"answer from {model}"

    monkeypatch.setattr(compare_module, "chat_completion", fake_chat_completion)
    monkeypatch.setattr(chat_module, "ensure_local_servers", lambda fused, base: {})

    app = FastAPI()
    app.include_router(chat_module.router)
    app.dependency_overrides[get_db] = lambda: in_memory_db
    app.dependency_overrides[get_current_user] = lambda: user

    with TestClient(app) as test_client:
        resp = test_client.post("/api/chat-sessions", json={
            "fine_tuned_model_id": ft.id,
            "compare_model_a": "gpt-4o-mini",
            "compare_model_b": "claude-opus-4-8",
        })
        assert resp.status_code == 201, resp.text
        test_client.session_id = resp.json()["id"]
        yield _Env(test_client, calls, failing, ft.id)


def _send(env, content):
    resp = env.client.post(
        f"/api/chat-sessions/{env.client.session_id}/messages",
        json={"content": content},
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def _user_contents(history):
    return [m["content"] for m in history if m["role"] == "user"]


def test_short_history_replays_in_full(env):
    """Below both caps nothing moves: the old full-replay behavior holds."""
    turn1 = _send(env, "first question")
    assert turn1["context_trim"] == {}
    turn2 = _send(env, "second question")
    assert turn2["context_trim"] == {}

    history = _last_history(env, "gpt-4o-mini")
    assert history[0]["role"] == "system"
    assert _user_contents(history) == ["first question", "second question"]
    assert any(m["role"] == "assistant" and m["content"] == "answer from gpt-4o-mini"
               for m in history)


def test_turn_cap_keeps_most_recent_and_reports(env):
    """Beyond CONTEXT_MAX_TURNS the OLDEST turns drop; every column pays
    the same count here (all columns answered every turn)."""
    n = 12  # sends; the last send has 11 stored prior turns vs cap 8
    for i in range(1, n):
        turn = _send(env, f"q{i}")
        # first trim lands on send #10: 9 prior turns vs cap 8.
        expected = {label: max(0, (i - 1) - chat_module.CONTEXT_MAX_TURNS)
                    for label in LABELS}
        if i >= 10:
            assert turn["context_trim"] == {k: v for k, v in expected.items() if v}
        else:
            assert turn["context_trim"] == {}

    turn = _send(env, f"q{n}")
    kept = chat_module.CONTEXT_MAX_TURNS
    dropped = (n - 1) - kept
    assert turn["context_trim"] == {label: dropped for label in LABELS}

    history = _last_history(env, "gpt-4o-mini")
    # System + the kept newest turns + the brand-new user message.
    assert history[0]["role"] == "system"
    assert _user_contents(history) == [f"q{i}" for i in range(n - kept, n + 1)]
    for gone in range(1, n - kept):
        assert f"q{gone}" not in [m["content"] for m in history]


def test_char_budget_drops_oldest_even_under_turn_cap(env, monkeypatch):
    """A budget squeeze trims even while the count is inside the cap; the
    newest stored turn stays when it has company to evict."""
    monkeypatch.setattr(chat_module, "CONTEXT_CHAR_BUDGET", 150)
    _send(env, "q1")
    _send(env, "q2")
    calls_before = len(env.calls)
    turn = _send(env, "q3")

    history = _last_history(env, "gpt-4o-mini")
    # 150 chars cannot hold system + 2 stored turns + new user, but it keeps
    # the newest stored turn (q2) — the squeeze drops the OLDEST first.
    assert _user_contents(history) == ["q2", "q3"]
    assert "q1" not in [m["content"] for m in history]
    assert turn["context_trim"]["openai"] == 1
    # The send fired for real: every column got a fresh call this turn.
    assert {c["model"] for c in env.calls[calls_before:]} == {
        "/fake/fused_model", BASE_MODEL, "gpt-4o-mini", "claude-opus-4-8"}


def test_newest_turn_never_dropped_and_system_always_rides(env, monkeypatch):
    """A hopeless budget (1 char) must still produce system + at least one
    stored turn + the new user message — never a context-empty replay."""
    monkeypatch.setattr(chat_module, "CONTEXT_CHAR_BUDGET", 1)
    _send(env, "q1")
    _send(env, "q2")
    _send(env, "q3")
    turn = _send(env, "q4")

    history = _last_history(env, "gpt-4o-mini")
    assert history[0]["role"] == "system"
    assert history[-1] == {"role": "user", "content": "q4"}
    assert _user_contents(history) == ["q3", "q4"]  # only the newest survivor
    assert len([m for m in history if m["role"] == "assistant"]) == 1
    # q1 and q2 evicted by budget, then one more by chain: 2 turns dropped.
    assert turn["context_trim"]["openai"] == 2

    # The very first send of a session has NO stored turns at all — the
    # fast path must not trim (nothing to drop) even under the hostile
    # budget: system + new user, untouched.
    resp = env.client.post("/api/chat-sessions", json={"fine_tuned_model_id": env.ft_id})
    assert resp.status_code == 201, resp.text
    sid2 = resp.json()["id"]
    r2 = env.client.post(f"/api/chat-sessions/{sid2}/messages",
                         json={"content": "fresh first"})
    assert r2.status_code == 201, r2.text
    assert r2.json()["context_trim"] == {}
    h2 = _last_history(env, "gpt-4o-mini")
    assert [m["content"] for m in h2][0] == h2[0]["content"]  # system leads
    assert h2[-1] == {"role": "user", "content": "fresh first"}
    assert _user_contents(h2) == ["fresh first"]  # even q4 is not in THIS session


def test_trim_respects_error_row_exclusion(env, monkeypatch):
    """The S75 invariant holds INSIDE the window: a failed turn's error text
    never replays, and its user turn still counts as a stored turn."""
    monkeypatch.setattr(chat_module, "CONTEXT_MAX_TURNS", 2)
    env.failing.add("gpt-4o-mini")
    _send(env, "q1")          # openai fails this turn -> error row, no replay
    env.failing.clear()
    _send(env, "q2")          # answered
    _send(env, "q3")          # answered
    turn = _send(env, "q4")   # prior = g1(q1), g2(q2,a2), g3(q3,a3); cap 2

    history = _last_history(env, "gpt-4o-mini")
    assert _user_contents(history) == ["q2", "q3", "q4"]
    # Two assistant entries survive (q2's and q3's answers); q1 has none —
    # its error row stays out of the replay even inside the kept window.
    assistants = [m for m in history if m["role"] == "assistant"]
    assert len(assistants) == 2
    assert all(a["content"] == "answer from gpt-4o-mini" for a in assistants)
    assert all("provider down" not in m["content"] for m in history)
    assert turn["context_trim"]["openai"] == 1


def test_full_transcript_persists_despite_trim(env):
    """Trimming the replay must never trim the DATABASE: after a long
    session, GET /messages still returns every user turn ever sent."""
    for i in range(1, 11):
        _send(env, f"q{i}")
    stored = env.client.get(
        f"/api/chat-sessions/{env.client.session_id}/messages").json()
    users = [m["content"] for m in stored if m["role"] == "user"]
    assert users == [f"q{i}" for i in range(1, 11)]
    # And the leaderboard's reply counts see all answers, trimmed or not.
    scores = env.client.get(
        f"/api/chat-sessions/{env.client.session_id}/scores").json()
    openai = next(s for s in scores["scores"] if s["label"] == "openai")
    assert openai["replies"] == 10


def test_real_app_surfaces_context_trim():
    """S74 rule 5: pin the field against the REAL main.app, not a fixture
    app — a schema that only exists on a hand-mounted router is the exact
    mount-drift bug class the month closed with."""
    import main

    schema = main.app.openapi()
    turn_out = schema["components"]["schemas"]["ChatTurnOut"]["properties"]
    assert "context_trim" in turn_out
    assert turn_out["context_trim"]["additionalProperties"] == {"type": "integer"}
    assert "/api/chat-sessions/{session_id}/messages" in schema["paths"]
