"""S72 regressions: library/visibility fuzz pass.

A seeded random world (users, lanes, datasets, Q&A pairs, models, mixed
private/public visibility) is run through the FULL principal × endpoint
matrix, and every answer is checked against ground truth computed from the
rows themselves — never a hardcoded per-case table. The invariants pinned:

- S31 404-no-leak: a 404 for a row that EXISTS is indistinguishable from
  the 404 for a ghost id (same status, same detail wording), for every
  gated endpoint; a stranger's private row also never appears in library
  or search results (existence, name, ids all stay dark);
- the library is never a side door: /api/library/datasets/{id} 404s a
  private row for its OWN owner, and /api/fine-tuned-models/{id}/modelfile
  stays owner-only even for public rows (S62);
- public ≠ writable: reads answer owner-or-public, every mutation path
  (PUT, use-case suggestion) stays owner-only, answering 404-not-403 to
  strangers;
- S8 lane gate: a service lane's dedupe/merge/delete are 403 even on its
  OWN rows and on nonexistent ids (the gate runs before the lookup —
  pinned in test_lane_write_gate... so the fuzz oracle matches the
  router), while its reads/creates pass;
- the matrix itself is state-preserving by construction (dry runs, no-op
  re-writes; the mutating pair-create/delete probes run against SCRATCH
  rows in the deterministic tests below) and the test PROVES it: a full
  snapshot of every world row + pair count before/after must match;
- no response ever leaks owner emails (lmt-pytest.dev), hashed_password,
  or "@" in library owner labels (the masking rule from S48/S53).

Determinism: the fuzz is driven by random.Random(seed) — fixed seeds, so
CI reproduces every probe order byte-for-byte while still covering the
interaction space a hand-written matrix would miss.
"""

import random

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from core.fts import ensure_fts
from core.security import get_current_user, is_service_lane
from database import get_db
from models.dataset import Dataset
from models.fine_tuned_model import FineTunedModel
from models.qa_pair import QAPair
from models.training_run import TrainingRun
from models.user import User
from routers import dataset as dataset_module
from routers import fine_tuned_model as ftm_module
from routers import library as library_module
from routers import qa_pair as qa_pair_module
from routers import search as search_module

# Ghost ids far outside anything the world generator can produce: every
# 404 on a real-but-invisible row must read EXACTLY like these.
GHOST_DS = 999_991
GHOST_MODEL = 999_997

MAIL_DOMAIN = "mail.lmt-pytest.dev"


# --------------------------------------------------------------------------
# world generation + fixtures
# --------------------------------------------------------------------------

@pytest.fixture()
def fuzz_app(in_memory_db):
    """All visibility-bearing routers on one app, switchable principal."""
    ensure_fts(in_memory_db)  # triggers live BEFORE inserts (migration order)
    in_memory_db.commit()

    state = {"user": None}
    app = FastAPI()
    for mod in (dataset_module, qa_pair_module, ftm_module, library_module,
                search_module):
        app.include_router(mod.router)
    app.dependency_overrides[get_db] = lambda: in_memory_db
    app.dependency_overrides[get_current_user] = lambda: state["user"]

    with TestClient(app) as test_client:
        yield test_client, (lambda u: state.update(user=u))


def _build_world(db, rng, seed):
    """Random but always-balanced world: 4 principals, 6 datasets with
    mixed visibility + unique canary terms, 3 models with mixed
    visibility. Returns live ORM rows keyed by id, plus the canary map."""
    users = {}
    for name, lane in (("alice", False), ("bob", False), ("carol", False),
                       ("lane", True)):
        u = User(email=f"s72-{name}-{seed}@{MAIL_DOMAIN}",
                 hashed_password="x", display_name=f"{name.title()} F")
        if lane:
            u.lane_name = f"s72-{name}-{seed}"
        db.add(u)
        db.commit()
        db.refresh(u)
        users[name] = u

    datasets = {}
    canaries = {}
    topics = ["refund policy", "coffee brewing", "bond yields",
              "sourdough", "visa forms", "telescope collimation"]
    for i, topic in enumerate(topics):
        owner = users[rng.choice(list(users))]
        visibility = "public" if rng.random() < 0.5 else "private"
        canary = f"s72x{seed}k{i}"
        ds = Dataset(user_id=owner.id, name=f"s72priv-{seed}-{i}",
                     description=f"{canary} notes about {topic}",
                     source="manual", visibility=visibility)
        db.add(ds)
        db.commit()
        db.refresh(ds)
        # exactly one canary pair per dataset; the generic pairs share no
        # query terms with any canary, so hits attribute cleanly per row.
        db.add(QAPair(dataset_id=ds.id,
                      question=f"what does {canary} mean?",
                      answer=f"{canary} explained here"))
        for j in range(rng.randint(0, 2)):
            db.add(QAPair(dataset_id=ds.id, question=f"generic q {i}-{j}?",
                          answer=f"generic a {i}-{j}."))
        db.commit()
        datasets[ds.id] = ds
        canaries[ds.id] = canary

    models = {}
    for i in range(3):
        owner = users[rng.choice(list(users))]
        owned = [d for d in datasets.values() if d.user_id == owner.id]
        ds = rng.choice(owned) if owned else rng.choice(list(datasets.values()))
        run = TrainingRun(user_id=owner.id, dataset_id=ds.id,
                          base_model="Llama-3.2-1B", status="complete")
        db.add(run)
        db.commit()
        db.refresh(run)
        m = FineTunedModel(user_id=owner.id, training_run_id=run.id,
                           name=f"s72tune-{seed}-{i}", base_model=run.base_model,
                           status="ready",
                           visibility="public" if rng.random() < 0.5 else "private")
        db.add(m)
        db.commit()
        db.refresh(m)
        models[m.id] = m
    return users, datasets, models, canaries


def _snapshot(db):
    """Every state the matrix could silently corrupt: dataset rows (owner,
    visibility, text), pair counts, model rows."""
    ds = {
        d.id: (d.user_id, d.visibility, d.name, d.description,
               db.query(QAPair).filter(QAPair.dataset_id == d.id).count())
        for d in db.query(Dataset)
    }
    ms = {m.id: (m.user_id, m.visibility, m.name) for m in db.query(FineTunedModel)}
    return ds, ms


# --------------------------------------------------------------------------
# oracle: ground truth straight from the ORM rows, never a literal table
# --------------------------------------------------------------------------

def _exp_read(p, row):
    """S31 owner-or-public READ gate."""
    return 200 if (row.user_id == p.id or row.visibility == "public") else 404


def _exp_owner_only(p, row):
    """mutation gate: owner or a stranger-facing 404 (public included)."""
    return 200 if row.user_id == p.id else 404


# --------------------------------------------------------------------------
# the fuzz matrix
# --------------------------------------------------------------------------

@pytest.mark.parametrize("seed", [7, 72, 20261128])
def test_visibility_fuzz_matrix(fuzz_app, in_memory_db, seed):
    client, act = fuzz_app
    rng = random.Random(seed)
    users, datasets, models, canaries = _build_world(in_memory_db, rng, seed)

    # world sanity: both visibility tiers must actually be exercised
    vis = {d.visibility for d in datasets.values()} | {m.visibility for m in models.values()}
    assert vis == {"private", "public"}, "fuzz world degenerated — generator bug"

    principals = list(users.values())

    def check(resp, expected, ghost_detail=None, label=""):
        assert resp.status_code == expected, \
            f"{label}: {resp.status_code} != {expected} :: {resp.text[:200]}"
        if expected == 404:
            # the core S31 invariant: invisible-existing == nonexistent
            assert resp.json()["detail"] == ghost_detail, \
                f"{label}: 404 wording differs from ghost — existence leaked"
        if resp.status_code < 300:
            body = resp.text
            assert MAIL_DOMAIN not in body, f"{label}: owner email leaked"
            assert "hashed_password" not in body, f"{label}: password hash leaked"

    # ghost references per endpoint family (all must be clean 404s — probe
    # as a HUMAN principal, so no S8 lane 403 poisons the ghost wording)
    act(rng.choice([u for u in principals if not is_service_lane(u)]))
    ghosts = {
        "ds": client.get(f"/api/datasets/{GHOST_DS}").json()["detail"],
        "ds_put": client.put(f"/api/datasets/{GHOST_DS}", json={"description": "x"}).json()["detail"],
        "ds_pairs": client.get(f"/api/datasets/{GHOST_DS}/qa-pairs").json()["detail"],
        "ds_export": client.get(f"/api/datasets/{GHOST_DS}/export").json()["detail"],
        "ds_sugg": client.post(f"/api/datasets/{GHOST_DS}/use-case-suggestion").json()["detail"],
        "ds_dedupe": client.post(f"/api/datasets/{GHOST_DS}/dedupe", json={"dry_run": True}).json()["detail"],
        "ds_merge": client.post(f"/api/datasets/{GHOST_DS}/merge",
                                json={"source_dataset_id": GHOST_DS + 1, "dry_run": True}).json()["detail"],
        "model": client.get(f"/api/fine-tuned-models/{GHOST_MODEL}").json()["detail"],
        "model_vis": client.patch(f"/api/fine-tuned-models/{GHOST_MODEL}/visibility",
                                  json={"visibility": "private"}).json()["detail"],
        "modelfile": client.get(f"/api/fine-tuned-models/{GHOST_MODEL}/modelfile").json()["detail"],
        "lib_detail": client.get(f"/api/library/datasets/{GHOST_DS}").json()["detail"],
    }
    for v in ghosts.values():
        assert isinstance(v, str) and v, f"ghost probe leaked body shape: {v!r}"

    before = _snapshot(in_memory_db)

    ds_ids = list(datasets)
    for ds_id in rng.sample(ds_ids, len(ds_ids)):
        ds = in_memory_db.get(Dataset, ds_id)
        for p in rng.sample(principals, len(principals)):
            act(p)
            is_lane = is_service_lane(p)
            owns = ds.user_id == p.id
            visible = owns or ds.visibility == "public"
            canary = canaries[ds_id]

            # --- reads: owner-or-public --------------------------------------
            r = client.get(f"/api/datasets/{ds_id}")
            check(r, _exp_read(p, ds), ghosts["ds"], f"read ds {ds_id}/{p.email}")
            if r.status_code == 200:
                assert r.json()["visibility"] == ds.visibility

            r = client.get(f"/api/datasets/{ds_id}/qa-pairs")
            check(r, _exp_read(p, ds), ghosts["ds_pairs"], f"pairs {ds_id}/{p.email}")
            if r.status_code == 200:
                n_pairs = in_memory_db.query(QAPair).filter(
                    QAPair.dataset_id == ds_id).count()
                assert len(r.json()) == n_pairs

            r = client.get(f"/api/datasets/{ds_id}/export")
            check(r, _exp_read(p, ds), ghosts["ds_export"], f"export {ds_id}/{p.email}")
            if r.status_code == 200:
                n_pairs = in_memory_db.query(QAPair).filter(
                    QAPair.dataset_id == ds_id).count()
                assert len([ln for ln in r.text.splitlines() if ln.strip()]) == n_pairs

            # --- non-mutating writes: owner-only, 404 to strangers -------------
            # (PUT re-writes the SAME description; suggestion never writes)
            r = client.put(f"/api/datasets/{ds_id}", json={"description": ds.description})
            check(r, _exp_owner_only(p, ds), ghosts["ds_put"], f"put ds {ds_id}/{p.email}")

            r = client.post(f"/api/datasets/{ds_id}/use-case-suggestion")
            check(r, _exp_owner_only(p, ds), ghosts["ds_sugg"], f"sugg {ds_id}/{p.email}")

            # --- dedupe/merge (dry runs) + the S8 lane gate --------------------
            src = rng.choice(ds_ids + [ds_id])  # sometimes self → the 400 path
            if is_lane:
                # gate fires BEFORE the lookup: even a ghost source gets 403,
                # never the 404 wording (pinned per-id in the scratch test).
                r = client.post(f"/api/datasets/{ds_id}/dedupe", json={"dry_run": True})
                assert r.status_code == 403 and "dedupe" in r.json()["detail"], \
                    f"lane dedupe gate broke on {ds_id}"
                r = client.post(f"/api/datasets/{ds_id}/merge",
                                json={"source_dataset_id": src, "dry_run": True})
                assert r.status_code == 403 and "merge" in r.json()["detail"], \
                    f"lane merge gate broke on {ds_id}"
            else:
                r = client.post(f"/api/datasets/{ds_id}/dedupe", json={"dry_run": True})
                check(r, _exp_owner_only(p, ds), ghosts["ds_dedupe"],
                      f"dedupe {ds_id}/{p.email}")
                if r.status_code == 200:
                    n_pairs = in_memory_db.query(QAPair).filter(
                        QAPair.dataset_id == ds_id).count()
                    assert r.json()["total_pairs"] == n_pairs
                    assert r.json()["dry_run"] is True

                if not owns:
                    exp, ghost = 404, ghosts["ds_merge"]
                elif src == ds_id:
                    exp, ghost = 400, None
                elif in_memory_db.get(Dataset, src).user_id != p.id:
                    exp, ghost = 404, ghosts["ds_merge"]  # foreign PUBLIC source 404s too
                else:
                    exp, ghost = 200, None
                r = client.post(f"/api/datasets/{ds_id}/merge",
                                json={"source_dataset_id": src, "dry_run": True})
                check(r, exp, ghost, f"merge {ds_id}<-{src}/{p.email}")
                if r.status_code == 200:
                    body = r.json()
                    src_count = in_memory_db.query(QAPair).filter(
                        QAPair.dataset_id == src).count()
                    assert body["moved"] + body["skipped_duplicates"] == src_count
                    assert body["source_remaining"] == src_count - body["moved"]

            # --- library: strictly public, no owner side door -----------------
            r = client.get(f"/api/library/datasets/{ds_id}")
            exp = 200 if ds.visibility == "public" else 404  # 404 EVEN for owner
            check(r, exp, ghosts["lib_detail"], f"lib detail {ds_id}/{p.email}")
            if r.status_code == 200:
                for value in r.json()["owner"].values():
                    assert "@" not in str(value)  # masked labels only

            # --- search: the S31 gate inside SQL, probed per canary -----------
            r = client.get("/api/search", params={"q": canary})
            assert r.status_code == 200
            body = r.json()
            hit_ds = [d["id"] for d in body["datasets"]]
            hit_pairs = [pr["dataset_id"] for pr in body["pairs"]]
            if visible:
                assert hit_ds == [ds_id] and hit_pairs == [ds_id], \
                    f"search hid a visible row: {ds_id}/{p.email}"
            else:
                assert hit_ds == [] and hit_pairs == []
                # the echo of the query string is OUR data, not a leak; the
                # row's own name must never ride along with zero hits.
                assert ds.name not in r.text, \
                    f"search leaked a private row name: {ds_id}/{p.email}"

    # --- models matrix -------------------------------------------------------
    for m_id in rng.sample(list(models), len(models)):
        m = in_memory_db.get(FineTunedModel, m_id)
        for p in rng.sample(principals, len(principals)):
            act(p)
            owns = m.user_id == p.id
            r = client.get(f"/api/fine-tuned-models/{m_id}")
            check(r, _exp_read(p, m), ghosts["model"], f"read model {m_id}/{p.email}")
            # no-op visibility re-assert (same value) — owner-only
            r = client.patch(f"/api/fine-tuned-models/{m_id}/visibility",
                             json={"visibility": m.visibility})
            check(r, 200 if owns else 404, ghosts["model_vis"], f"vis patch {m_id}/{p.email}")
            # S62: owner-only EVEN for public rows (device-local paths)
            r = client.get(f"/api/fine-tuned-models/{m_id}/modelfile")
            check(r, 200 if owns else 404, ghosts["modelfile"], f"modelfile {m_id}/{p.email}")

    # --- library list: the public census, per principal ------------------------
    for p in rng.sample(principals, len(principals)):
        act(p)
        r = client.get("/api/library")
        assert r.status_code == 200
        body = r.json()
        assert sorted(d["id"] for d in body["datasets"]) == sorted(
            d.id for d in datasets.values() if d.visibility == "public")
        assert sorted(m["id"] for m in body["models"]) == sorted(
            m.id for m in models.values() if m.visibility == "public")
        assert "@" not in r.text and MAIL_DOMAIN not in r.text

    # --- the matrix promised to change nothing; prove it -----------------------
    assert _snapshot(in_memory_db) == before, "fuzz matrix mutated the world"


# --------------------------------------------------------------------------
# mutating probes answer through SCRATCH rows (deterministic complements)
# --------------------------------------------------------------------------

def test_delete_owner_only_lane_refused_everywhere(fuzz_app, in_memory_db):
    """DELETE is the one irreversible endpoint: gate order pinned —
    owner 204 and the row is gone; stranger 404 (no leak, even on a PUBLIC
    row, the row survives); lane 403 even on its OWN row, before any
    existence answer."""
    client, act = fuzz_app
    rng = random.Random(72)
    users, _, _, _ = _build_world(in_memory_db, rng, 72)
    alice, bob, lane = users["alice"], users["bob"], users["lane"]

    def scratch(owner, visibility):
        ds = Dataset(user_id=owner.id, name="scratch", description="s",
                     source="manual", visibility=visibility)
        in_memory_db.add(ds)
        in_memory_db.commit()
        in_memory_db.refresh(ds)
        return ds

    # owner deletes own private row
    ds = scratch(alice, "private")
    act(alice)
    assert client.delete(f"/api/datasets/{ds.id}").status_code == 204
    assert in_memory_db.get(Dataset, ds.id) is None

    # stranger deletes a PUBLIC row of alice: 404 (ghost wording), survives
    ds = scratch(alice, "public")
    act(bob)
    r = client.delete(f"/api/datasets/{ds.id}")
    assert r.status_code == 404 and r.json()["detail"] == "Dataset not found"
    assert in_memory_db.get(Dataset, ds.id) is not None

    # lane delete on its own row: 403 BEFORE the lookup — row survives
    ds = scratch(lane, "private")
    act(lane)
    r = client.delete(f"/api/datasets/{ds.id}")
    assert r.status_code == 403 and "delete" in r.json()["detail"]
    assert in_memory_db.get(Dataset, ds.id) is not None

    # lane delete on the stranger row: still 403 (the gate, not the ghost)
    act(lane)
    assert client.delete(f"/api/datasets/{ds.id}").status_code == 403


def test_pair_writes_owner_only_lanes_create(fuzz_app, in_memory_db):
    """S8/S31 on the pair surface: create answers owner-only (lane owns its
    creates), a stranger's POST against a PUBLIC dataset is a ghost-worded
    404 and never touches the pair count."""
    client, act = fuzz_app
    rng = random.Random(7)
    users, _, _, _ = _build_world(in_memory_db, rng, 7)
    alice, bob, lane = users["alice"], users["bob"], users["lane"]

    def scratch(owner, visibility):
        ds = Dataset(user_id=owner.id, name="scratch", description="s",
                     source="manual", visibility=visibility)
        in_memory_db.add(ds)
        in_memory_db.commit()
        in_memory_db.refresh(ds)
        return ds

    # owner creates: 201 and the count moves
    ds = scratch(alice, "private")
    act(alice)
    r = client.post(f"/api/datasets/{ds.id}/qa-pairs",
                    json={"question": "fuzz q?", "answer": "fuzz a."})
    assert r.status_code == 201
    assert in_memory_db.query(QAPair).filter(QAPair.dataset_id == ds.id).count() == 1

    # lane creates on its OWN scratch: allowed (S8 create right)
    ds_lane = scratch(lane, "private")
    act(lane)
    r = client.post(f"/api/datasets/{ds_lane.id}/qa-pairs",
                    json={"question": "lane q?", "answer": "lane a."})
    assert r.status_code == 201

    # stranger POSTs a pair on alice's PUBLIC scratch: 404 ghost wording,
    # count untouched — public grants reads, never writes
    ds_pub = scratch(alice, "public")
    act(bob)
    r = client.post(f"/api/datasets/{ds_pub.id}/qa-pairs",
                    json={"question": "intruder?", "answer": "no."})
    assert r.status_code == 404 and r.json()["detail"] == "Dataset not found"
    assert in_memory_db.query(QAPair).filter(
        QAPair.dataset_id == ds_pub.id).count() == 0


def test_lane_write_gate_precedes_existence_answer(fuzz_app, in_memory_db):
    """The oracle the fuzz relies on: lane dedupe/merge/delete answer 403
    even for ids that do not exist — the S8 gate runs before any row
    lookup — while the lane's READS stay open on public rows."""
    client, act = fuzz_app
    rng = random.Random(11)
    users, datasets, _, _ = _build_world(in_memory_db, rng, 11)
    lane = users["lane"]

    act(lane)
    for path, body in (("dedupe", {"dry_run": True}),
                       ("merge", {"source_dataset_id": GHOST_DS, "dry_run": True})):
        r = client.post(f"/api/datasets/{GHOST_DS}/{path}", json=body)
        assert r.status_code == 403, f"ghost {path}: expected the pre-lookup lane gate"

    mine = [d for d in datasets.values() if d.user_id == lane.id]
    for d in mine:
        for path, body in (("dedupe", {"dry_run": True}),
                           ("merge", {"source_dataset_id": GHOST_DS, "dry_run": True})):
            r = client.post(f"/api/datasets/{d.id}/{path}", json=body)
            assert r.status_code == 403, f"own-row {path}: lane gate must precede ownership"

    # reads stay open: the lane reads a public row (S8 read right; whose it
    # is doesn't matter — public answers owner-or-public for everyone)
    pub = next(d for d in datasets.values() if d.visibility == "public")
    assert client.get(f"/api/datasets/{pub.id}").status_code == 200
