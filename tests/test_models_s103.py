"""S103 regressions: the base-model catalog (ROADMAP "Additional small model
families beyond Llama").

Guarantees covered:
- the catalog is coherent: unique repos, default present, every training repo
  is 4-bit with a bf16 fuse twin, and there are families BEYOND Llama;
- export.fuse_base_for is generated from the same table (no drift) and keeps
  its honest unknown-model passthrough;
- GET /api/training-runs/models answers the catalog (declared before /{run_id},
  so "models" is not swallowed by the int path param);
- POST /api/training-runs accepts EVERY catalog repo (201 + echo), refuses
  unknown ones with a 400 naming the supported list — before the 425 preflight
  (bad model = the request's fault, not the platform's) — and never schedules
  a refused run; blank/absent base_model keeps the historical default.
- rule 5 (S74 lesson): /api/training-runs/models exists on the REAL main.app
  openapi, not just on fixture-mounted routers.

The runner and the MLX preflight are faked (VPS suite runs on Linux), so this
tests the catalog gate, not training.
"""

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from core.security import get_current_user
from database import get_db
from models.dataset import Dataset
from models.qa_pair import QAPair
from models.user import User
from routers import training_run as tr_module
from training.export import fuse_base_for
from training.models import CATALOG, DEFAULT_REPO, FUSE_MAP


def test_catalog_coherence():
    repos = [m["repo"] for m in CATALOG]
    assert len(repos) == len(set(repos)), "duplicate repo ids in the catalog"
    assert DEFAULT_REPO in repos, "the default must itself be a catalog entry"
    assert len({m["family"] for m in CATALOG}) >= 3, "the whole point is families beyond Llama"
    for m in CATALOG:
        assert m["repo"].endswith("-4bit"), f"{m['repo']}: QLoRA base must be a 4-bit MLX repo"
        assert m["fuse_base"].endswith("-bf16"), f"{m['repo']}: fuse twin must be bf16 (RESEARCH_MLX)"
        assert m["fuse_base"].lower().replace("-bf16", "") == m["repo"].lower().replace("-4bit", ""), (
            f"{m['repo']}: fuse twin must be the same model, full precision"
        )
        for field in ("label", "family", "params", "note"):
            assert m[field].strip(), f"{m['repo']}: empty {field}"
        assert 100 <= m["approx_disk_mb"] <= 8000
    assert set(FUSE_MAP) == set(repos), "fuse map and catalog must be one table"


def test_fuse_map_generated_from_catalog():
    # The S62 no-drift lesson: export.py reads the catalog, not its own dict.
    assert fuse_base_for(DEFAULT_REPO) == FUSE_MAP[DEFAULT_REPO]
    qwen = "mlx-community/Qwen2.5-1.5B-Instruct-4bit"
    assert fuse_base_for(qwen) == "mlx-community/Qwen2.5-1.5B-Instruct-bf16"
    # Honest passthrough preserved for unmapped (already full-precision) bases.
    assert fuse_base_for("some-org/own-bf16-model") == "some-org/own-bf16-model"


@pytest.fixture()
def train_env(in_memory_db, monkeypatch):
    monkeypatch.setattr(tr_module, "mlx_training_available", lambda: (True, ""))
    started: list[int] = []

    def fake_run_training(run_id: int) -> None:
        started.append(run_id)

    monkeypatch.setattr(tr_module, "run_training", fake_run_training)

    user = User(email="s103@mail.lmt-pytest.dev", hashed_password="x", display_name="S103")
    in_memory_db.add(user)
    in_memory_db.commit()
    in_memory_db.refresh(user)
    ds = Dataset(user_id=user.id, name="s103-ds", description="d", source="manual")
    in_memory_db.add(ds)
    in_memory_db.commit()
    in_memory_db.refresh(ds)
    in_memory_db.add(QAPair(dataset_id=ds.id, question="q", answer="a"))
    in_memory_db.commit()

    app = FastAPI()
    app.include_router(tr_module.router)
    app.dependency_overrides[get_db] = lambda: in_memory_db
    app.dependency_overrides[get_current_user] = lambda: user
    with TestClient(app) as client:
        yield client, ds, started


def test_models_endpoint_answers_the_catalog(train_env):
    client, _ds, _started = train_env
    r = client.get("/api/training-runs/models")
    assert r.status_code == 200, r.text
    rows = r.json()
    assert [m["repo"] for m in rows] == [m["repo"] for m in CATALOG]
    assert sum(1 for m in rows if m["is_default"]) == 1
    default = next(m for m in rows if m["is_default"])
    assert default["repo"] == DEFAULT_REPO
    # fuse_base stays backend-side (the twin is runner knowledge, not UI data).
    assert all("fuse_base" not in m for m in rows)
    # The path is NOT swallowed by /{run_id} (which would 422 "models").
    assert isinstance(rows, list) and len(rows) == len(CATALOG)


def test_start_accepts_every_catalog_repo(train_env):
    from models.training_run import TrainingRun

    client, ds, started = train_env
    db = client.app.dependency_overrides[get_db]()
    repos = {m["repo"] for m in CATALOG}
    for repo in sorted(repos):
        r = client.post("/api/training-runs", json={"dataset_id": ds.id, "base_model": repo})
        assert r.status_code == 201, (repo, r.text)
        assert r.json()["base_model"] == repo
        # Deactivate so S59's per-user serialization doesn't block the next.
        run = db.query(TrainingRun).filter(TrainingRun.id == r.json()["id"]).first()
        run.status = "completed"
        db.commit()
    assert len(started) == len(repos), "every accepted start scheduled exactly once"


def test_start_refuses_unknown_model_before_preflight(train_env):
    client, ds, started = train_env
    r = client.post(
        "/api/training-runs", json={"dataset_id": ds.id, "base_model": "mlx-community/Nonexistent-9B-4bit"}
    )
    assert r.status_code == 400, r.text
    detail = r.json()["detail"]
    assert "Nonexistent-9B-4bit" in detail and "Llama 3.2 1B" in detail and "Qwen" in detail
    assert len(started) == 0, "a refused start must schedule nothing"


def test_unknown_model_400_beats_425_on_a_non_mac(monkeypatch, in_memory_db):
    # Order pin: a bad model is the request's fault (400), not the platform's
    # (425) — so the gate lives BEFORE the preflight. Use the REAL preflight
    # here; on the Linux VPS it would answer 425 for a VALID model.
    from models.dataset import Dataset
    from models.qa_pair import QAPair
    from models.user import User

    user = User(email="s103b@mail.lmt-pytest.dev", hashed_password="x", display_name="B")
    in_memory_db.add(user)
    in_memory_db.commit()
    in_memory_db.refresh(user)
    ds = Dataset(user_id=user.id, name="b", description="d", source="manual")
    in_memory_db.add(ds)
    in_memory_db.commit()
    in_memory_db.refresh(ds)
    in_memory_db.add(QAPair(dataset_id=ds.id, question="q", answer="a"))
    in_memory_db.commit()

    app = FastAPI()
    app.include_router(tr_module.router)
    app.dependency_overrides[get_db] = lambda: in_memory_db
    app.dependency_overrides[get_current_user] = lambda: user
    with TestClient(app) as client:
        unknown = client.post("/api/training-runs", json={"dataset_id": ds.id, "base_model": "bogus/x"})
        assert unknown.status_code == 400, unknown.text
        valid = client.post("/api/training-runs", json={"dataset_id": ds.id, "base_model": DEFAULT_REPO})
        # Valid model on a non-Mac still 425s (#42); on Darwin it would 201.
        assert valid.status_code in (425, 201)


def test_blank_and_absent_base_model_keep_the_default(train_env):
    client, ds, _started = train_env
    r_absent = client.post("/api/training-runs", json={"dataset_id": ds.id})
    assert r_absent.status_code == 201, r_absent.text
    assert r_absent.json()["base_model"] == DEFAULT_REPO

    r_blank = client.post("/api/training-runs", json={"dataset_id": ds.id, "base_model": "   "})
    # Blank collapses to the default rather than 400ing — normalize_repo's
    # honest shape, pinned so a UI reset can never send "   " into a run row.
    assert r_blank.status_code == 409, r_blank.text  # blocked by the active default run (S59)

    from models.training_run import TrainingRun

    db = client.app.dependency_overrides[get_db]()
    for run in db.query(TrainingRun).all():
        run.status = "failed"
    db.commit()
    r2 = client.post("/api/training-runs", json={"dataset_id": ds.id, "base_model": "  "})
    assert r2.status_code == 201, r2.text
    assert r2.json()["base_model"] == DEFAULT_REPO


def test_real_app_mounts_the_models_path():
    # Rule 5 (S74 lesson): the catalog route answers on the REAL main.app —
    # fixture-mounted tests hide mount bugs.
    import main

    paths = set(main.app.openapi()["paths"].keys())
    assert "/api/training-runs/models" in paths
