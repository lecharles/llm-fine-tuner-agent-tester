"""S107 regressions: prune the shelf — run/model/session deletes with the
S56 dry_run preview and honest cascade counts.

Guarantees covered:
- DELETE /api/training-runs/{id}: terminal rows only (queued/running 409),
  owner-scoped 404-no-leak (byte-identical to the ghost id), S8 lane 403
  BEFORE the lookup; dry_run counts == committed counts and writes nothing;
  the cascade forgets the run's fused model record, the compare sessions
  anchored on it, and every message (S75 error rows included); the workspace
  folder is reported and removed on a real prune (absent on the hosted box).
- DELETE /api/fine-tuned-models/{id}: same gates; the training run SURVIVES
  (history keeps provenance); a public row is still owner-only (strangers
  404 — public is a read, not a write; S72 rule); workspace is always None.
- DELETE /api/chat-sessions/{id}: transcript-only cascade; lanes MAY prune
  their own sessions (operational scratch, pinned decision); foreign ids
  404 with the S31 wording.
- Rule 5 (S74 lesson): the delete verbs answer on the REAL main.app schema.
"""

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from core.security import get_current_user
from database import get_db
from models.chat_message import ChatMessage
from models.chat_session import ChatSession
from models.dataset import Dataset
from models.fine_tuned_model import FineTunedModel
from models.qa_pair import QAPair
from models.training_run import TrainingRun
from models.user import User
from routers import chat as chat_module
from routers import fine_tuned_model as ftm_module
from routers import training_run as tr_module


@pytest.fixture()
def prune_env(in_memory_db, tmp_path, monkeypatch):
    # The router's workspace lookup points into a tmp dir (the real
    # backend/_training_runs must never be touched by the suite).
    monkeypatch.setattr(tr_module, "run_dir_for", lambda run_id: tmp_path / str(run_id))

    users = {}
    for name, lane in (("owner", False), ("other", False), ("lane", True)):
        u = User(email=f"s107-{name}@mail.lmt-pytest.dev", hashed_password="x",
                 display_name=name)
        if lane:
            u.lane_name = f"s107-lane-{name}"
        in_memory_db.add(u)
        in_memory_db.commit()
        in_memory_db.refresh(u)
        users[name] = u

    ds = Dataset(user_id=users["owner"].id, name="s107-ds", description="d", source="manual")
    in_memory_db.add(ds)
    in_memory_db.commit()
    in_memory_db.refresh(ds)
    in_memory_db.add(QAPair(dataset_id=ds.id, question="q", answer="a"))
    in_memory_db.commit()

    state = {"user": users["owner"]}
    app = FastAPI()
    app.include_router(tr_module.router)
    app.include_router(ftm_module.router)
    app.include_router(chat_module.router)
    app.dependency_overrides[get_db] = lambda: in_memory_db
    app.dependency_overrides[get_current_user] = lambda: state["user"]
    with TestClient(app) as client:
        yield client, {"users": users, "ds": ds, "as": lambda u: state.update(user=u),
                       "tmp": tmp_path}


def _seed_run(db, user, ds, status="completed"):
    run = TrainingRun(user_id=user.id, dataset_id=ds.id, base_model="m", method="qlora",
                      iters=10, status=status)
    db.add(run)
    db.commit()
    db.refresh(run)
    return run


def _seed_model(db, user, run, name="s107-model", visibility="private"):
    model = FineTunedModel(user_id=user.id, training_run_id=run.id, name=name,
                           base_model="m", status="ready", visibility=visibility)
    db.add(model)
    db.commit()
    db.refresh(model)
    return model


def _seed_session(db, user, model, n_msgs):
    s = ChatSession(user_id=user.id, fine_tuned_model_id=model.id, title="t")
    db.add(s)
    db.commit()
    db.refresh(s)
    for i in range(n_msgs):
        db.add(ChatMessage(chat_session_id=s.id, role="user" if i % 2 else "assistant",
                           model_label=None if i % 2 else "fine_tuned",
                           content=f"m{i}",
                           status="error" if i == n_msgs - 1 and n_msgs % 2 == 0 else None))
    db.commit()
    return s


def _count(db, m):
    return db.query(m).count()


# ---------- training-run prune ----------

def test_run_prune_preview_matches_commit(prune_env, in_memory_db):
    client, ctx = prune_env
    owner, ds = ctx["users"]["owner"], ctx["ds"]
    run = _seed_run(in_memory_db, owner, ds)
    model = _seed_model(in_memory_db, owner, run)
    _seed_session(in_memory_db, owner, model, 3)
    _seed_session(in_memory_db, owner, model, 2)  # one carries an S75 error row

    prev = client.delete(f"/api/training-runs/{run.id}?dry_run=true").json()
    assert prev == {"kind": "training_run", "id": run.id, "dry_run": True,
                    "models_deleted": 1, "sessions_deleted": 2, "messages_deleted": 5,
                    "workspace": "absent"}
    # dry_run wrote NOTHING (S56 rule)
    assert _count(in_memory_db, TrainingRun) == 1 and _count(in_memory_db, FineTunedModel) == 1
    assert _count(in_memory_db, ChatSession) == 2 and _count(in_memory_db, ChatMessage) == 5

    done = client.delete(f"/api/training-runs/{run.id}").json()
    assert done["dry_run"] is False
    assert (done["models_deleted"], done["sessions_deleted"], done["messages_deleted"]) == (1, 2, 5)
    assert client.get(f"/api/training-runs/{run.id}").status_code == 404
    assert client.get("/api/fine-tuned-models").json() == []
    assert client.get("/api/chat-sessions").json() == []
    assert _count(in_memory_db, ChatMessage) == 0
    # the dataset is NOT collateral damage
    assert _count(in_memory_db, Dataset) == 1


def test_active_runs_refuse_pruning(prune_env, in_memory_db):
    client, ctx = prune_env
    owner, ds = ctx["users"]["owner"], ctx["ds"]
    for status_name in ("queued", "running"):
        run = _seed_run(in_memory_db, owner, ds, status=status_name)
        r = client.delete(f"/api/training-runs/{run.id}")
        assert r.status_code == 409
        assert status_name in r.json()["detail"]
        assert client.get(f"/api/training-runs/{run.id}").status_code == 200  # survives


def test_run_prune_no_leak_matrix(prune_env, in_memory_db):
    client, ctx = prune_env
    owner, other, ds = ctx["users"]["owner"], ctx["users"]["other"], ctx["ds"]
    run = _seed_run(in_memory_db, owner, ds)

    ctx["as"](other)
    foreign = client.delete(f"/api/training-runs/{run.id}")
    ghost = client.delete("/api/training-runs/999997")
    assert foreign.status_code == 404 == ghost.status_code
    assert foreign.json()["detail"] == ghost.json()["detail"]  # byte-identical wording
    ctx["as"](owner)
    assert _count(in_memory_db, TrainingRun) == 1  # stranger's 404 deleted nothing


def test_lane_403_precedes_lookup(prune_env, in_memory_db):
    client, ctx = prune_env
    owner, lane, ds = ctx["users"]["owner"], ctx["users"]["lane"], ctx["ds"]
    run = _seed_run(in_memory_db, owner, ds)
    model = _seed_model(in_memory_db, owner, run)
    ctx["as"](lane)
    r = client.delete("/api/training-runs/999991")  # nonexistent id...
    assert r.status_code == 403 and "lanes" in r.json()["detail"].lower()  # ...still 403
    assert client.delete(f"/api/training-runs/{run.id}").status_code == 403
    m = client.delete(f"/api/fine-tuned-models/{model.id}")
    assert m.status_code == 403 and "lanes" in m.json()["detail"].lower()
    assert _count(in_memory_db, TrainingRun) == 1 and _count(in_memory_db, FineTunedModel) == 1


def test_workspace_states(prune_env, in_memory_db):
    client, ctx = prune_env
    owner, ds, tmp = ctx["users"]["owner"], ctx["ds"], ctx["tmp"]
    run = _seed_run(in_memory_db, owner, ds)
    folder = tmp / str(run.id)
    (folder / "adapters").mkdir(parents=True)
    (folder / "train.log").write_text("Iter 1: loss 2.0\n")

    prev = client.delete(f"/api/training-runs/{run.id}?dry_run=true").json()
    assert prev["workspace"] == "present"
    assert folder.exists()  # the preview never touches disk

    done = client.delete(f"/api/training-runs/{run.id}").json()
    assert done["workspace"] == "removed"
    assert not folder.exists()
    # a second, model-less run on a machine with no folder: honest "absent"
    bare = _seed_run(in_memory_db, owner, ds, status="failed")
    assert client.delete(f"/api/training-runs/{bare.id}").json()["workspace"] == "absent"


# ---------- model prune ----------

def test_model_prune_keeps_run_and_history(prune_env, in_memory_db):
    client, ctx = prune_env
    owner, ds = ctx["users"]["owner"], ctx["ds"]
    run = _seed_run(in_memory_db, owner, ds)
    model = _seed_model(in_memory_db, owner, run, visibility="public")
    _seed_session(in_memory_db, owner, model, 4)

    prev = client.delete(f"/api/fine-tuned-models/{model.id}?dry_run=true").json()
    assert prev["kind"] == "fine_tuned_model" and prev["models_deleted"] == 1
    assert prev["sessions_deleted"] == 1 and prev["messages_deleted"] == 4
    assert prev["workspace"] is None  # the bytes were never the hub's (S26)

    done = client.delete(f"/api/fine-tuned-models/{model.id}").json()
    assert done == prev | {"dry_run": False}
    # the record is gone...
    assert client.get("/api/fine-tuned-models").json() == []
    assert _count(in_memory_db, ChatSession) == 0 and _count(in_memory_db, ChatMessage) == 0
    # ...the run stays in history with its provenance intact
    hist = client.get("/api/training-runs/history").json()
    assert len(hist) == 1 and hist[0]["id"] == run.id


def test_public_model_still_owner_only_for_prune(prune_env, in_memory_db):
    client, ctx = prune_env
    owner, other, ds = ctx["users"]["owner"], ctx["users"]["other"], ctx["ds"]
    run = _seed_run(in_memory_db, owner, ds)
    model = _seed_model(in_memory_db, owner, run, visibility="public")
    ctx["as"](other)
    foreign = client.delete(f"/api/fine-tuned-models/{model.id}")
    ghost = client.delete("/api/fine-tuned-models/999997")
    assert foreign.status_code == 404 == ghost.status_code
    assert foreign.json()["detail"] == ghost.json()["detail"]
    ctx["as"](owner)
    assert _count(in_memory_db, FineTunedModel) == 1  # public ≠ writable (S72)


# ---------- session prune ----------

def test_session_prune_cascades_transcript(prune_env, in_memory_db):
    client, ctx = prune_env
    owner, ds = ctx["users"]["owner"], ctx["ds"]
    run = _seed_run(in_memory_db, owner, ds)
    model = _seed_model(in_memory_db, owner, run)
    s1 = _seed_session(in_memory_db, owner, model, 6)
    s2 = _seed_session(in_memory_db, owner, model, 1)

    prev = client.delete(f"/api/chat-sessions/{s1.id}?dry_run=true").json()
    assert prev == {"kind": "chat_session", "id": s1.id, "dry_run": True,
                    "models_deleted": 0, "sessions_deleted": 1, "messages_deleted": 6,
                    "workspace": None}
    assert _count(in_memory_db, ChatMessage) == 7  # preview wrote nothing

    done = client.delete(f"/api/chat-sessions/{s1.id}").json()
    assert done["messages_deleted"] == 6 and done["dry_run"] is False
    ids = [row["id"] for row in client.get("/api/chat-sessions").json()]
    assert ids == [s2.id]  # sibling session untouched
    assert _count(in_memory_db, ChatMessage) == 1
    assert client.get(f"/api/chat-sessions/{s1.id}/messages").status_code == 404


def test_session_prune_lanes_may_clear_their_own_scratch(prune_env, in_memory_db):
    # Pinned decision (code comment in routers/chat.py): compare sessions are
    # operational scratch, not the durable shelf — unlike run/model prunes, the
    # lane gate does NOT apply; the owner check still does.
    client, ctx = prune_env
    owner, lane, ds = ctx["users"]["owner"], ctx["users"]["lane"], ctx["ds"]
    run = _seed_run(in_memory_db, owner, ds)
    model = _seed_model(in_memory_db, owner, run)
    mine = _seed_session(in_memory_db, owner, model, 2)
    ctx["as"](lane)
    assert client.delete(f"/api/chat-sessions/{mine.id}").status_code == 404  # not theirs
    assert _count(in_memory_db, ChatSession) == 1  # owner's row survives a stranger's try


def test_prune_verbs_answer_on_the_real_app():
    # S74 lesson (lane rule 5): fixture-mounted tests hide mount bugs. The
    # openapi census of the REAL app must carry all three delete verbs.
    import main

    paths = main.app.openapi()["paths"]
    for p in ("/api/training-runs/{run_id}",
              "/api/fine-tuned-models/{model_id}",
              "/api/chat-sessions/{session_id}"):
        assert p in paths, f"{p} missing from main.app"
        assert "delete" in paths[p], f"{p} has no DELETE verb on main.app"
