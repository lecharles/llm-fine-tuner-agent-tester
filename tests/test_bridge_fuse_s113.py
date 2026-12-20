"""S113 regressions: the fuse + serve handoffs.

Three of the five bridge scopes (`fuse`, `export`, `serve`) were grantable
for six weeks with no web surface ever dispatching them — the companion
implemented job_fuse/job_serve, the hub dispatches any kind, but only
`status` (probe) and `train` (Train page) had doors. These tests pin the
two new doors against the SAME contract S50 set for train:

- POST /api/bridge/permissions/{id}/fuse dispatches a fuse (or export, when
  only that scope was granted) job frame carrying the device-local run_id,
  returns a job id (202) without waiting;
- POST /api/bridge/permissions/{id}/serve dispatches an `ollama pull` job
  with the validated model tag;
- consent gates identical to train: foreign perm → 404, revoked → 409,
  scope missing in the DB grant → 403 (before any dispatch), no live
  session → 409, live session lacking the scope → 403;
- the payload validators (run_id >= 1; Ollama-tag-shaped model) 422 before
  a frame is ever built;
- the job view the UI polls exposes the terminal result (fused size_mb /
  installed flag) once the companion answers;
- and per the S74 lesson: both routes exist on the REAL main.app.

No real sockets — the fake-websocket harness is the S50 one.
"""

import asyncio
import json

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from core import bridge
from core.security import get_current_user
from database import get_db
from models.user import User
from routers import bridge as bridge_module


class FakeWS:
    """A websocket stand-in that records the job frames the hub sends."""

    def __init__(self):
        self.sent = []
        self.closed = False

    async def send_text(self, payload: str) -> None:
        self.sent.append(json.loads(payload))

    async def close(self, code: int = 1000, reason: str = "") -> None:
        self.closed = True


@pytest.fixture()
def handoff_env(in_memory_db):
    """App with the bridge router + a fake authenticated owner; companion
    sessions are registered per test so scope combinations stay explicit."""
    user = User(email="s113@mail.lmt-pytest.dev", hashed_password="x", display_name="S113")
    in_memory_db.add(user)
    in_memory_db.commit()
    in_memory_db.refresh(user)

    app = FastAPI()
    app.include_router(bridge_module.router)
    app.include_router(bridge_module.ws_router)
    app.dependency_overrides[get_db] = lambda: in_memory_db
    app.dependency_overrides[get_current_user] = lambda: user

    bridge.SESSIONS.clear()
    bridge.JOBS.clear()
    bridge._RESULTS.clear()
    bridge._BG_TASKS.clear()

    with TestClient(app) as test_client:
        yield test_client, user, in_memory_db

    # Teardown matters as much as setup: SESSIONS is module-level hub state
    # keyed by permission id, and every in-memory DB restarts its ids at 1 —
    # a leftover fake session would make a LATER file's fresh permission
    # report online=True (the S25 token test reads exactly that flag).
    bridge.SESSIONS.clear()
    bridge.JOBS.clear()
    bridge._RESULTS.clear()
    bridge._BG_TASKS.clear()


def _make_perm(test_client, scopes):
    resp = test_client.post("/api/bridge/permissions",
                            json={"name": "studio-mac", "scopes": list(scopes)})
    assert resp.status_code == 201, resp.text
    return resp.json()


def _register_session(perm_id: int, user_id: int, scopes):
    ws = FakeWS()
    loop = asyncio.new_event_loop()
    try:
        loop.run_until_complete(bridge.register_session(
            ws, permission_id=perm_id, user_id=user_id,
            name="studio-mac", scopes=list(scopes),
        ))
    finally:
        loop.close()
    return ws


# --- fuse: happy path -------------------------------------------------------

def test_fuse_dispatch_frame(handoff_env):
    test_client, user, _ = handoff_env
    perm = _make_perm(test_client, ("status", "train", "fuse"))
    ws = _register_session(perm["id"], user.id, ("status", "train", "fuse"))

    resp = test_client.post(f"/api/bridge/permissions/{perm['id']}/fuse",
                            json={"run_id": 7})
    assert resp.status_code == 202, resp.text
    body = resp.json()
    assert body["kind"] == "fuse"
    assert body["status"] == "awaiting_result"
    assert body["companion"] == "studio-mac"
    assert body["summary"] == "fuse run 7 on the Mac"

    assert len(ws.sent) == 1
    frame = ws.sent[0]
    assert frame["type"] == "job" and frame["kind"] == "fuse"
    assert frame["payload"] == {"run_id": 7}


def test_fuse_export_scope_alone_dispatches_export_kind(handoff_env):
    """fuse/export share the companion implementation; an export-only grant
    must still open the door, riding the scope the grant actually lists."""
    test_client, user, _ = handoff_env
    perm = _make_perm(test_client, ("status", "export"))
    ws = _register_session(perm["id"], user.id, ("status", "export"))

    resp = test_client.post(f"/api/bridge/permissions/{perm['id']}/fuse",
                            json={"run_id": 3})
    assert resp.status_code == 202, resp.text
    assert resp.json()["kind"] == "export"
    assert ws.sent[0]["kind"] == "export"
    assert ws.sent[0]["payload"] == {"run_id": 3}


def test_fuse_run_id_validated(handoff_env):
    test_client, user, _ = handoff_env
    perm = _make_perm(test_client, ("fuse",))
    _register_session(perm["id"], user.id, ("fuse",))
    for bad in ({"run_id": 0}, {"run_id": -2}, {"run_id": "seven"}, {}):
        resp = test_client.post(f"/api/bridge/permissions/{perm['id']}/fuse", json=bad)
        assert resp.status_code == 422, bad


# --- fuse: consent gates ----------------------------------------------------

def test_fuse_requires_scope_in_db_grant(handoff_env):
    test_client, user, _ = handoff_env
    perm = _make_perm(test_client, ("status", "train"))
    ws = _register_session(perm["id"], user.id, ("status", "train"))

    resp = test_client.post(f"/api/bridge/permissions/{perm['id']}/fuse",
                            json={"run_id": 1})
    assert resp.status_code == 403
    assert "'fuse' (or 'export') scope" in resp.json()["detail"]
    assert ws.sent == []  # nothing dispatched


def test_fuse_revoked_permission_409(handoff_env):
    test_client, user, _ = handoff_env
    perm = _make_perm(test_client, ("fuse",))
    _register_session(perm["id"], user.id, ("fuse",))
    assert test_client.post(f"/api/bridge/permissions/{perm['id']}/revoke").status_code == 200

    resp = test_client.post(f"/api/bridge/permissions/{perm['id']}/fuse",
                            json={"run_id": 1})
    assert resp.status_code == 409
    assert resp.json()["detail"] == "Bridge permission is revoked"


def test_fuse_offline_companion_409(handoff_env):
    test_client, user, _ = handoff_env
    perm = _make_perm(test_client, ("fuse",))
    # No _register_session: the DB grant exists, the socket does not.
    resp = test_client.post(f"/api/bridge/permissions/{perm['id']}/fuse",
                            json={"run_id": 1})
    assert resp.status_code == 409
    assert "No live companion" in resp.json()["detail"]


def test_fuse_session_scope_mismatch_403(handoff_env):
    """DB says fuse, but the dialing session paired before the scope was
    added — send_job's live check must refuse (and say to re-pair)."""
    test_client, user, _ = handoff_env
    perm = _make_perm(test_client, ("status", "fuse"))
    ws = _register_session(perm["id"], user.id, ("status",))

    resp = test_client.post(f"/api/bridge/permissions/{perm['id']}/fuse",
                            json={"run_id": 1})
    assert resp.status_code == 403
    assert "re-pair" in resp.json()["detail"]
    assert ws.sent == []


def test_fuse_foreign_permission_404_no_leak(handoff_env):
    test_client, _user, db = handoff_env
    perm = _make_perm(test_client, ("fuse",))
    _register_session(perm["id"], _user.id, ("fuse",))

    stranger = User(email="stranger@mail.lmt-pytest.dev", hashed_password="x",
                    display_name="Stranger")
    db.add(stranger)
    db.commit()
    db.refresh(stranger)
    test_client.app.dependency_overrides[get_current_user] = lambda: stranger

    resp = test_client.post(f"/api/bridge/permissions/{perm['id']}/fuse",
                            json={"run_id": 1})
    ghost = test_client.post("/api/bridge/permissions/999991/fuse",
                             json={"run_id": 1})
    assert resp.status_code == ghost.status_code == 404
    # Byte-identical wording: existence never leaks through the error body.
    assert resp.json()["detail"] == ghost.json()["detail"]


# --- serve: happy path + validation ------------------------------------------

def test_serve_dispatch_frame_and_strip(handoff_env):
    test_client, user, _ = handoff_env
    perm = _make_perm(test_client, ("status", "serve"))
    ws = _register_session(perm["id"], user.id, ("status", "serve"))

    resp = test_client.post(f"/api/bridge/permissions/{perm['id']}/serve",
                            json={"model": "  llama3.2:1b  "})
    assert resp.status_code == 202, resp.text
    body = resp.json()
    assert body["kind"] == "serve"
    assert body["summary"] == "ollama pull llama3.2:1b"

    assert len(ws.sent) == 1
    assert ws.sent[0]["type"] == "job" and ws.sent[0]["kind"] == "serve"
    assert ws.sent[0]["payload"] == {"model": "llama3.2:1b"}  # stripped


@pytest.mark.parametrize("bad", [
    "", " ", "bad model name", "rm -rf /", "model;echo", "qu\"ote",
    "-flag", "x" * 121,
])
def test_serve_rejects_non_tag_shapes(handoff_env, bad):
    test_client, user, _ = handoff_env
    perm = _make_perm(test_client, ("serve",))
    ws = _register_session(perm["id"], user.id, ("serve",))
    resp = test_client.post(f"/api/bridge/permissions/{perm['id']}/serve",
                            json={"model": bad})
    assert resp.status_code == 422, repr(bad)
    assert ws.sent == []  # rejected before any frame is built


@pytest.mark.parametrize("good", ["llama3.2:1b", "hf.co/org/model:q4_K_M", "phi4"])
def test_serve_accepts_real_tag_shapes(handoff_env, good):
    test_client, user, _ = handoff_env
    perm = _make_perm(test_client, ("serve",))
    _register_session(perm["id"], user.id, ("serve",))
    resp = test_client.post(f"/api/bridge/permissions/{perm['id']}/serve",
                            json={"model": good})
    assert resp.status_code == 202, good


def test_serve_requires_scope_and_live_session(handoff_env):
    test_client, user, _ = handoff_env
    perm = _make_perm(test_client, ("status", "train"))
    resp = test_client.post(f"/api/bridge/permissions/{perm['id']}/serve",
                            json={"model": "llama3.2:1b"})
    assert resp.status_code == 403  # scope gate precedes the offline check

    perm2 = _make_perm(test_client, ("serve",))
    resp = test_client.post(f"/api/bridge/permissions/{perm2['id']}/serve",
                            json={"model": "llama3.2:1b"})
    assert resp.status_code == 409  # granted but nobody dialing in


# --- the job view the UI polls (result passthrough) ---------------------------

def test_fuse_result_visible_in_job_view(handoff_env):
    test_client, user, _ = handoff_env
    perm = _make_perm(test_client, ("fuse",))
    _register_session(perm["id"], user.id, ("fuse",))

    ack = test_client.post(f"/api/bridge/permissions/{perm['id']}/fuse",
                           json={"run_id": 9}).json()
    # Awaiting: the view exposes no result yet.
    mid = test_client.get(f"/api/bridge/jobs/{ack['job_id']}").json()
    assert mid["status"] == "awaiting_result" and mid["result"] == {}

    # Simulate the companion's terminal answer folding into the record
    # (what await_job does on the result frame — same field writes).
    rec = bridge.JOBS[ack["job_id"]]
    rec.status = "done"
    rec.result = {"run_id": 9, "gguf_path": "_training_runs/9/fused_model",
                  "size_mb": 2048}
    view = test_client.get(f"/api/bridge/jobs/{ack['job_id']}").json()
    assert view["status"] == "done"
    assert view["result"]["size_mb"] == 2048
    assert view["result"]["run_id"] == 9


def test_jobs_list_carries_fuse_and_serve_rows(handoff_env):
    test_client, user, _ = handoff_env
    perm = _make_perm(test_client, ("fuse", "serve"))
    _register_session(perm["id"], user.id, ("fuse", "serve"))
    test_client.post(f"/api/bridge/permissions/{perm['id']}/fuse", json={"run_id": 2})
    test_client.post(f"/api/bridge/permissions/{perm['id']}/serve", json={"model": "qwen2.5:0.5b"})

    rows = test_client.get("/api/bridge/jobs").json()
    assert {r["kind"] for r in rows} == {"fuse", "serve"}
    # Newest-first and slim (the list view never carries events/results).
    assert "events" not in rows[0] and "result" not in rows[0]


# --- rule 5 (S74 lesson): the doors are on the REAL app ------------------------

def test_real_app_mounts_fuse_and_serve_routes():
    import main

    paths = set(main.app.openapi()["paths"].keys())
    assert "/api/bridge/permissions/{permission_id}/fuse" in paths
    assert "/api/bridge/permissions/{permission_id}/serve" in paths
