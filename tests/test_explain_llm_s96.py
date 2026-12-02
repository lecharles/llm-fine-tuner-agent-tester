"""S96 regressions: error explainer phase 2 — LLM escalation of failures.

Guarantees covered:
- POST /api/training-runs/{id}/explain-llm merges deterministic rule entries
  first + the model's reading after, each tagged source "rule" / "llm";
- the generic "Unclassified failure" fallback is dropped when the model
  actually answered (its advice is "copy to issue #33" — noise under a real
  explanation) but KEPT when the model degraded;
- provider failure never 500s: 200 + llm_used=False + actionable error line;
- junk model output (wrong types, oversized fields, > MAX_ENTRIES) is
  sanitized, never rendered raw, never fatal;
- the prompt sent out is REDACTED (sk-*/hf_/ghp_/key=value shapes) and
  tail-CLIPPED to the bounded log window;
- per-(run, error) caching: a second click reuses the stored answer and does
  not spend another call;
- a run with no recorded error text answers 400; foreign runs 404 with the
  standard no-leak wording (S31);
- GET /{id}/explain stays byte-identical to the S29 contract (no source key,
  no LLM call on a pure read);
- the new path is mounted on the REAL main app (S74 lane rule).

The provider boundary (api_agents.call_json_tool) is faked throughout — the
hermetic rule holds: no test here ever talks to a network.
"""

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from core.security import get_current_user
from database import get_db
from models.dataset import Dataset
from models.training_run import TrainingRun
from models.user import User
from routers import training_run as tr_module
from training import explainer_llm

UNMATCHED = "FATAL: frobnicator disagreed with quux (code 0xC0FFEE)"
OOM = "RuntimeError: out of memory while allocating Metal buffer"
FAKE_ANTHROPIC_KEY = "sk-ant-DEADBEEFcafe1234567890ABCD"
FAKE_HF_KEY = "hf_FakeToken1234567890abcdef"


@pytest.fixture(autouse=True)
def _clean_cache():
    # The LLM cache is process-global by design (restart-clears); tests must
    # not bleed cached answers into each other.
    explainer_llm.reset_cache()
    yield
    explainer_llm.reset_cache()


@pytest.fixture()
def env(in_memory_db, monkeypatch):
    """Router mounted with one owner, one stranger, and runs on demand.
    The provider call is swapped for a controllable recorder."""
    users = {}
    for name in ("owner", "stranger"):
        u = User(email=f"s96-{name}@mail.lmt-pytest.dev", hashed_password="x", display_name=name)
        in_memory_db.add(u)
        in_memory_db.commit()
        in_memory_db.refresh(u)
        users[name] = u
    ds = Dataset(user_id=users["owner"].id, name="s96-ds", description="d", source="manual")
    in_memory_db.add(ds)
    in_memory_db.commit()
    in_memory_db.refresh(ds)

    calls = []

    def fake_llm(system, user, tool_name, input_schema, max_tokens):
        calls.append({"system": system, "user": user})
        result = fake_llm.reply if callable(fake_llm.reply) else fake_llm.reply
        if isinstance(result, Exception):
            raise result
        return result

    fake_llm.reply = {"entries": []}
    monkeypatch.setattr(explainer_llm, "call_json_tool", fake_llm)

    state = {"user": users["owner"]}
    app = FastAPI()
    app.include_router(tr_module.router)
    app.dependency_overrides[get_db] = lambda: in_memory_db
    app.dependency_overrides[get_current_user] = lambda: state["user"]
    with TestClient(app) as client:
        yield client, {"users": users, "ds": ds, "db": in_memory_db, "calls": calls, "llm": fake_llm, "as": lambda u: state.update(user=u)}


def _failed_run(db, user, ds, error_text, status="failed"):
    run = TrainingRun(
        user_id=user.id, dataset_id=ds.id, base_model="m", method="qlora",
        iters=10, status=status, error_message=error_text,
    )
    db.add(run)
    db.commit()
    db.refresh(run)
    return run


def _ai(entries):
    return {"entries": entries}


GOOD_AI = [
    {"title": "The frobnicator protocol changed", "cause": "quux returned 0xC0FFEE.", "fix": "Update mlx-lm and retry."},
    {"title": "Driver mismatch", "cause": "Metal driver disagreed.", "fix": "Restart the Mac."},
]


def test_generic_fallback_replaced_by_ai(env):
    client, ctx = env
    run = _failed_run(ctx["db"], ctx["users"]["owner"], ctx["ds"], UNMATCHED)
    ctx["llm"].reply = _ai(GOOD_AI)
    r = client.post(f"/api/training-runs/{run.id}/explain-llm")
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["llm_used"] is True and body["cached"] is False and body["error"] is None
    # The generic "Unclassified failure" entry is gone; both AI entries rode in.
    assert all(e["title"] != "Unclassified failure" for e in body["entries"])
    assert [e["source"] for e in body["entries"]] == ["llm", "llm"]
    assert body["entries"][0]["title"] == GOOD_AI[0]["title"]
    assert len(ctx["calls"]) == 1


def test_rule_hits_kept_first_and_deduped(env):
    client, ctx = env
    run = _failed_run(ctx["db"], ctx["users"]["owner"], ctx["ds"], OOM)
    # Fake returns the OOM rule's own title (must dedup) plus one fresh entry.
    ctx["llm"].reply = _ai(
        [{"title": "Not enough memory (OOM)", "cause": "x", "fix": "y"},
         {"title": "Metal driver version too old", "cause": "c", "fix": "f"}]
    )
    body = client.post(f"/api/training-runs/{run.id}/explain-llm").json()
    titles = [e["title"] for e in body["entries"]]
    assert titles[0] == "Not enough memory (OOM)"
    assert body["entries"][0]["source"] == "rule"  # rule wins the duplicate
    assert titles.count("Not enough memory (OOM)") == 1
    assert "Metal driver version too old" in titles
    assert [e["source"] for e in body["entries"]] == ["rule", "llm"]


def test_provider_failure_degrades_honestly(env):
    client, ctx = env
    run = _failed_run(ctx["db"], ctx["users"]["owner"], ctx["ds"], UNMATCHED)
    ctx["llm"].reply = RuntimeError("Anthropic: no key; OpenAI: no key; Ollama: unreachable")
    r = client.post(f"/api/training-runs/{run.id}/explain-llm")
    assert r.status_code == 200, r.text  # never a 500 because a model said no
    body = r.json()
    assert body["llm_used"] is False and body["cached"] is False
    assert "could not answer" in body["error"] and "issue" in "".join(
        e["fix"] for e in body["entries"]
    )  # generic fallback (pointing at issue #33) still on screen
    assert body["entries"][0]["source"] == "rule"
    assert body["entries"][0]["title"] == "Unclassified failure"


def test_junk_model_output_sanitized(env):
    client, ctx = env
    run = _failed_run(ctx["db"], ctx["users"]["owner"], ctx["ds"], UNMATCHED)
    junk = {"entries": [
        {"title": "ok one", "cause": "c", "fix": "f"},                      # valid
        {"title": "x" * 2000, "cause": None, "fix": 42},                    # oversized + null + int
        "not-a-dict",                                                       # dropped
        {},                                                                 # dropped
        {"title": "ok two", "cause": "c2", "fix": "f2"},
        {"title": "ok three", "cause": "c3", "fix": "f3"},
        {"title": "ok four", "cause": "c4", "fix": "f4"},                   # MAX_ENTRIES cap
        {"title": "too late", "cause": "c5", "fix": "f5"},
    ]}
    ctx["llm"].reply = junk
    body = client.post(f"/api/training-runs/{run.id}/explain-llm").json()
    assert body["llm_used"] is True
    assert len(body["entries"]) <= explainer_llm.MAX_ENTRIES
    for e in body["entries"]:
        assert all(isinstance(e[k], str) for k in ("title", "cause", "fix"))
        assert len(e["title"]) <= explainer_llm.FIELD_LIMIT
    titles = [e["title"] for e in body["entries"]]
    assert "too late" not in titles and "ok one" in titles


def test_prompt_redacts_secrets_and_clips_tail(env):
    client, ctx = env
    huge = (
        "HEAD-CANARY never reaches the prompt " + ("a" * 100) + "\n"
        + "x" * 9000 + "\n"
        + f"OPENAI_API_KEY={FAKE_HF_KEY}\n"
        + f"Authorization: Bearer {FAKE_ANTHROPIC_KEY}\n"
        + "TAIL-CANARY the actual exception\n"
    )
    run = _failed_run(ctx["db"], ctx["users"]["owner"], ctx["ds"], huge)
    ctx["llm"].reply = _ai(GOOD_AI)
    r = client.post(f"/api/training-runs/{run.id}/explain-llm")
    assert r.status_code == 200, r.text
    sent = ctx["calls"][0]["user"]
    # Secrets never leave the box, even fakes that look real.
    assert FAKE_HF_KEY not in sent and FAKE_ANTHROPIC_KEY not in sent
    assert "[REDACTED]" in sent
    # Bounded tail window: the tail is what matters in a traceback.
    assert "TAIL-CANARY" in sent and "HEAD-CANARY" not in sent
    assert explainer_llm.CLIP_MARKER in sent
    assert len(sent) <= explainer_llm.LOG_LIMIT + len(explainer_llm.CLIP_MARKER) + 400  # prompt overhead is small & bounded


def test_second_click_uses_cache_no_rebill(env):
    client, ctx = env
    run = _failed_run(ctx["db"], ctx["users"]["owner"], ctx["ds"], UNMATCHED)
    ctx["llm"].reply = _ai(GOOD_AI)
    first = client.post(f"/api/training-runs/{run.id}/explain-llm").json()
    assert first["cached"] is False and len(ctx["calls"]) == 1
    second = client.post(f"/api/training-runs/{run.id}/explain-llm").json()
    assert second["cached"] is True and second["llm_used"] is True
    assert len(ctx["calls"]) == 1  # one answer per (run, error), however many clicks
    assert [e["title"] for e in second["entries"]] == [e["title"] for e in first["entries"]]


def test_no_error_text_is_400(env):
    client, ctx = env
    run = _failed_run(ctx["db"], ctx["users"]["owner"], ctx["ds"], "   ")
    r = client.post(f"/api/training-runs/{run.id}/explain-llm")
    assert r.status_code == 400
    assert "no error text" in r.json()["detail"]
    assert ctx["calls"] == []  # and the model was never dialed


def test_owner_scoping_no_leak(env):
    client, ctx = env
    run = _failed_run(ctx["db"], ctx["users"]["owner"], ctx["ds"], UNMATCHED)
    ctx["as"](ctx["users"]["stranger"])
    r = client.post(f"/api/training-runs/{run.id}/explain-llm")
    assert r.status_code == 404
    ghost = client.post("/api/training-runs/999991/explain-llm")
    assert ghost.status_code == 404
    # byte-identical wording: existence never leaks through error bodies (S31)
    assert r.json()["detail"] == ghost.json()["detail"] == "Training run not found"
    assert ctx["calls"] == []


def test_get_explain_contract_unchanged_and_never_paid(env):
    client, ctx = env
    run = _failed_run(ctx["db"], ctx["users"]["owner"], ctx["ds"], UNMATCHED)
    body = client.get(f"/api/training-runs/{run.id}/explain").json()
    # S29 shape exactly: list of {title, cause, fix} — no source key, no LLM.
    assert isinstance(body, list) and len(body) == 1
    assert set(body[0].keys()) == {"title", "cause", "fix"}
    assert body[0]["title"] == "Unclassified failure"
    assert ctx["calls"] == []  # a pure read never spends a hosted call


def test_real_app_mounts_new_path():
    # S74 lane rule: fixture-mounted tests hide mount bugs — pin the route
    # against the REAL application object.
    import main

    paths = main.app.openapi()["paths"]
    assert "/api/training-runs/{run_id}/explain-llm" in paths
    assert "post" in paths["/api/training-runs/{run_id}/explain-llm"]
    assert "/api/training-runs/{run_id}/explain" in paths  # the S29 path survives
