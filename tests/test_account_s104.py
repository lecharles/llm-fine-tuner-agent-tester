"""S104 regressions: account data ownership — GET /api/auth/export and
DELETE /api/auth/account (the exit door for a public instance).

Guarantees covered:
- the export contains the FULL ownership graph (dataset + pairs, run, model,
  session + messages, bridge grant + artifact), counts honest, and NEVER any
  secret material (no password hashes, no bridge token hashes);
- the export is owner-scoped: a second user's rows never ride into it;
- delete with the WRONG password 400s and changes nothing;
- delete sweeps every owned row and every transitive row (messages, pairs,
  artifacts), leaves the OTHER user's graph untouched, and kills the
  still-valid JWT (subsequent /me is 401 — the honest stateless shape);
- service lanes get 403 and local mode gets 400 on delete (no person's
  password behind those identities / no hosted account to erase);
- rule 5 (S74 lesson): both routes exist on the REAL main.app openapi,
  with DELETE actually registered on /account.
"""

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from core.rate_limit import login_limiter
from core.security import create_access_token, get_current_user, hash_password
from database import get_db


PASSWORD = "correct-horse-9"


def _seed(db, tag: str, *, graph: bool):
    """A user; when graph=True also one row of everything they own."""
    from models.bridge import BridgePermission
    from models.chat_message import ChatMessage
    from models.chat_session import ChatSession
    from models.dataset import Dataset
    from models.device_artifact import DeviceArtifact
    from models.fine_tuned_model import FineTunedModel
    from models.qa_pair import QAPair
    from models.training_run import TrainingRun
    from models.user import User

    user = User(
        email=f"{tag}@mail.lmt-pytest.dev",
        hashed_password=hash_password(PASSWORD),
        display_name=tag.title(),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    if not graph:
        return user

    ds = Dataset(user_id=user.id, name=f"{tag}-ds", description="d", source="manual")
    db.add(ds)
    db.commit()
    db.refresh(ds)
    db.add(QAPair(dataset_id=ds.id, question=f"{tag}?", answer=f"{tag}!"))
    db.add(QAPair(dataset_id=ds.id, question=f"{tag}2?", answer=f"{tag}2!"))
    run = TrainingRun(
        user_id=user.id, dataset_id=ds.id, base_model="mlx-community/x-4bit",
        method="qlora", iters=20, status="completed",
    )
    db.add(run)
    db.commit()
    db.refresh(run)
    model = FineTunedModel(
        user_id=user.id, training_run_id=run.id, name=f"{tag}-m",
        base_model="mlx-community/x-4bit", status="ready",
    )
    db.add(model)
    db.commit()
    db.refresh(model)
    session = ChatSession(
        user_id=user.id, fine_tuned_model_id=model.id, title=f"{tag}-chat",
        compare_model_a="gpt-4o-mini", compare_model_b=None,
    )
    db.add(session)
    db.commit()
    db.refresh(session)
    db.add(ChatMessage(chat_session_id=session.id, role="user", content=f"{tag} hi"))
    db.add(
        ChatMessage(
            chat_session_id=session.id, role="assistant", model_label="base",
            content=f"{tag} hello", rating=1,
        )
    )
    perm = BridgePermission(
        user_id=user.id, name=f"{tag}-mac", scopes='["train","serve"]',
        token_hash=f"{tag}deadbeefcafe0011", status="active",
    )
    db.add(perm)
    db.commit()
    db.refresh(perm)
    db.add(
        DeviceArtifact(
            user_id=user.id, permission_id=perm.id, device_run_id=7,
            kind="gguf", name=f"{tag}.gguf", size_bytes=123,
        )
    )
    db.commit()
    return user


def _app(in_memory_db, user):
    from routers import auth

    app = FastAPI()
    app.include_router(auth.router)
    app.dependency_overrides[get_db] = lambda: in_memory_db
    app.dependency_overrides[get_current_user] = lambda: user
    return TestClient(app)


@pytest.fixture()
def two_users(in_memory_db):
    login_limiter.reset()
    a = _seed(in_memory_db, "alice", graph=True)
    b = _seed(in_memory_db, "bob", graph=True)
    return in_memory_db, a, b


def _all_rows(db):
    from models.bridge import BridgePermission
    from models.chat_message import ChatMessage
    from models.chat_session import ChatSession
    from models.dataset import Dataset
    from models.device_artifact import DeviceArtifact
    from models.fine_tuned_model import FineTunedModel
    from models.qa_pair import QAPair
    from models.training_run import TrainingRun
    from models.user import User

    return {
        "users": db.query(User).count(),
        "datasets": db.query(Dataset).count(),
        "qa_pairs": db.query(QAPair).count(),
        "runs": db.query(TrainingRun).count(),
        "models": db.query(FineTunedModel).count(),
        "sessions": db.query(ChatSession).count(),
        "messages": db.query(ChatMessage).count(),
        "perms": db.query(BridgePermission).count(),
        "artifacts": db.query(DeviceArtifact).count(),
    }


def test_export_contains_the_whole_graph_and_no_secrets(two_users):
    db, alice, _bob = two_users
    client = _app(db, alice)
    r = client.get("/api/auth/export")
    assert r.status_code == 200, r.text
    assert "attachment" in r.headers.get("content-disposition", "")
    out = r.json()

    assert out["schema"] == "llmtuner-account-export/1"
    assert out["user"]["email"] == "alice@mail.lmt-pytest.dev"
    assert len(out["datasets"]) == 1
    assert [p["answer"] for p in out["datasets"][0]["qa_pairs"]] == ["alice!", "alice2!"]
    assert out["training_runs"][0]["status"] == "completed"
    assert out["fine_tuned_models"][0]["name"] == "alice-m"
    assert len(out["chat_sessions"][0]["messages"]) == 2
    assert out["chat_sessions"][0]["messages"][1]["rating"] == 1
    assert out["bridge_permissions"][0]["scopes"] == ["train", "serve"]
    assert out["device_artifacts"][0]["kind"] == "gguf"
    assert out["counts"] == {
        "datasets": 1, "qa_pairs": 2, "training_runs": 1, "fine_tuned_models": 1,
        "chat_sessions": 1, "chat_messages": 2, "bridge_permissions": 1,
        "device_artifacts": 1,
    }
    # Secrets never ride: password hashes and bridge token hashes stay put.
    body = r.text
    assert "hashed_password" not in body
    assert "token_hash" not in body
    assert "alicedeadbeefcafe0011" not in body
    assert PASSWORD not in body


def test_export_is_owner_scoped(two_users):
    db, _alice, bob = two_users
    out = _app(db, bob).get("/api/auth/export").json()
    names = {d["name"] for d in out["datasets"]}
    assert names == {"bob-ds"}, f"alice leaked into bob's export: {names}"
    assert all("alice" not in m["content"] for s in out["chat_sessions"] for m in s["messages"])
    assert out["counts"]["qa_pairs"] == 2
    assert out["user"]["email"] == "bob@mail.lmt-pytest.dev"


def test_delete_wrong_password_changes_nothing(two_users):
    db, alice, bob = two_users
    before = _all_rows(db)
    r = _app(db, alice).request("DELETE", "/api/auth/account", json={"password": "not-the-pw"})
    assert r.status_code == 400, r.text
    assert "NOT deleted" in r.json()["detail"]
    assert _all_rows(db) == before, "a refused delete must not touch a single row"


def test_delete_sweeps_everything_and_leaves_others(two_users):
    db, alice, bob = two_users
    client = _app(db, alice)
    # Capture the id BEFORE the erase: the delete's commit expires the
    # instance and the row is gone, so a post-delete attribute load raises
    # ObjectDeletedError (the honest signal that the sweep really happened).
    alice_id = alice.id
    r = client.request("DELETE", "/api/auth/account", json={"password": PASSWORD})
    assert r.status_code == 204, r.text
    assert r.content == b""
    after = _all_rows(db)
    assert after == {
        "users": 1, "datasets": 1, "qa_pairs": 2, "runs": 1, "models": 1,
        "sessions": 1, "messages": 2, "perms": 1, "artifacts": 1,
    }, "bob's graph must survive byte-for-byte; only alice's rows go"
    from models.user import User

    # Bulk deletes bypass the identity map, so expire everything and read the
    # table fresh — the honest way to assert "no row with that id survives".
    db.expunge_all()
    assert db.query(User).filter(User.id == alice_id).first() is None
    assert db.query(User).filter(User.email == "bob@mail.lmt-pytest.dev").count() == 1


def test_deleted_user_token_is_401(in_memory_db):
    # The honest stateless-JWT shape: no revocation list — the user row is
    # gone, so get_current_user (REAL, not overridden) 401s on the still
    # syntactically valid token.
    login_limiter.reset()
    from routers import auth

    user = _seed(in_memory_db, "carol", graph=False)
    token = create_access_token(subject=str(user.id))

    app = FastAPI()
    app.include_router(auth.router)
    app.dependency_overrides[get_db] = lambda: in_memory_db
    client = TestClient(app)
    headers = {"Authorization": f"Bearer {token}"}
    assert client.get("/api/auth/me", headers=headers).status_code == 200

    r = client.request("DELETE", "/api/auth/account", headers=headers, json={"password": "wrong"})
    assert r.status_code == 400
    r = client.request("DELETE", "/api/auth/account", headers=headers, json={"password": PASSWORD})
    assert r.status_code == 204, r.text
    assert client.get("/api/auth/me", headers=headers).status_code == 401


def test_delete_refused_for_lanes_and_local_mode(two_users, monkeypatch):
    db, alice, _bob = two_users
    from config import settings
    from routers import auth as auth_module

    monkeypatch.setattr(auth_module, "is_service_lane", lambda u: True)
    r = _app(db, alice).request("DELETE", "/api/auth/account", json={"password": PASSWORD})
    assert r.status_code == 403, r.text
    assert "Service lanes" in r.json()["detail"]
    monkeypatch.setattr(auth_module, "is_service_lane", lambda u: False)

    monkeypatch.setattr(settings, "local_mode", True)
    r = _app(db, alice).request("DELETE", "/api/auth/account", json={"password": PASSWORD})
    assert r.status_code == 400, r.text
    assert "Local mode" in r.json()["detail"]
    monkeypatch.setattr(settings, "local_mode", False)


def test_real_app_exposes_both_routes():
    # Rule 5 (S74 lesson): mounted on the REAL main.app, DELETE and all.
    import main

    paths = main.app.openapi()["paths"]
    assert "/api/auth/export" in paths and "get" in paths["/api/auth/export"]
    assert "/api/auth/account" in paths and "delete" in paths["/api/auth/account"]
