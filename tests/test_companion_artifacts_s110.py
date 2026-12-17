"""S110: companion artifact-manifest scanning + reporting, on the VPS.

The reporting half of the S26 split: `scan_artifact_items` walks the run
workspaces and builds the metadata manifest the hub accepts; `_report_artifacts`
ships it as an `artifacts` frame. These tests prove the sender is (1) correct
about what lives where, (2) bounded about what it touches (small files only get
hashed), and (3) wire-compatible with the hub's own S26 schema — the items are
validated through `DeviceArtifactItem`/`ArtifactsFrame` themselves, so sender
and receiver can never drift without a red test.

No network, no mlx, no ollama; the "hub" here is a recording fake ws object.
"""

import asyncio
import hashlib
import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SPEC_PATH = ROOT / "companion" / "companion.py"

sys.path.insert(0, str(ROOT / "backend"))
from schemas.bridge import ArtifactsFrame, ARTIFACT_KINDS  # noqa: E402


def _load_companion():
    spec = importlib.util.spec_from_file_location("companion_s110", SPEC_PATH)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


mod = _load_companion()


def _mkrun(runs: Path, run_id: int, *, adapter_files=0, trainlog=None,
           ggufs=(), extra_fused=()):
    run = runs / str(run_id)
    run.mkdir(parents=True, exist_ok=True)
    if adapter_files:
        adapters = run / "adapters"
        adapters.mkdir(parents=True)
        for i in range(adapter_files):
            (adapters / f"weights-{i}.safetensors").write_bytes(b"x" * (100 + i))
    if trainlog is not None:
        (run / "train.log").write_text(trainlog)
    fused = run / "fused_model"
    if ggufs or extra_fused:
        fused.mkdir(parents=True)
    for name in ggufs:
        (fused / name).write_bytes(b"g" * 10)
    for name in extra_fused:
        (fused / name).write_bytes(b"s" * 10)
    return run


def _scan(runs, run_ids=None):
    return mod.scan_artifact_items(runs, run_ids)


class TestScan:
    def test_missing_dir_is_empty_not_error(self, tmp_path):
        assert _scan(tmp_path / "nope") == []

    def test_full_run_reports_all_kinds_newest_first(self, tmp_path):
        runs = tmp_path / "runs"
        _mkrun(runs, 7, adapter_files=2, trainlog="loss 1.0\nloss 0.5\n",
               ggufs=("m.gguf",))
        _mkrun(runs, 9, adapter_files=1, trainlog="hello")
        items = _scan(runs)
        # newest run id first
        assert [i["device_run_id"] for i in items][:2] == [9, 9]
        kinds7 = {i["kind"] for i in items if i["device_run_id"] == 7}
        assert kinds7 == {"adapter", "trainlog", "gguf"}
        # every reported kind is one the hub schema accepts
        assert all(i["kind"] in ARTIFACT_KINDS for i in items)

    def test_adapter_size_is_sum_of_files(self, tmp_path):
        runs = tmp_path / "runs"
        _mkrun(runs, 3, adapter_files=2)  # 100 + 101 bytes
        adapter = next(i for i in _scan(runs) if i["kind"] == "adapter")
        assert adapter["size_bytes"] == 201
        assert adapter["device_path"].endswith("adapters")

    def test_unreadable_entries_skipped_not_raised(self, tmp_path):
        # broken symlink inside adapters: getsize raises OSError -> skipped
        runs = tmp_path / "runs"
        run = _mkrun(runs, 4, adapter_files=1)
        (run / "adapters" / "dangling").symlink_to(run / "does-not-exist")
        adapter = next(i for i in _scan(runs) if i["kind"] == "adapter")
        assert adapter["size_bytes"] == 100  # only the real file counted

    def test_fused_without_gguf_reports_fused(self, tmp_path):
        runs = tmp_path / "runs"
        _mkrun(runs, 5, extra_fused=("model-00001.safetensors",))
        kinds = {i["kind"] for i in _scan(runs)}
        assert kinds == {"fused"}

    def test_multiple_ggufs_report_only_newest(self, tmp_path):
        runs = tmp_path / "runs"
        _mkrun(runs, 6, ggufs=("a-Q4.gguf", "b-Q8.gguf"))
        ggufs = [i for i in _scan(runs) if i["kind"] == "gguf"]
        assert len(ggufs) == 1 and ggufs[0]["name"] == "b-Q8.gguf"

    def test_run_ids_filter_restricts_scan(self, tmp_path):
        runs = tmp_path / "runs"
        _mkrun(runs, 1, trainlog="one")
        _mkrun(runs, 2, trainlog="two")
        items = _scan(runs, {2})
        assert items and all(i["device_run_id"] == 2 for i in items)
        assert _scan(runs, {99}) == []

    def test_non_numeric_dirs_are_ignored(self, tmp_path):
        runs = tmp_path / "runs"
        (runs / "scratch").mkdir(parents=True)
        (runs / "not-a-run" / "adapters").mkdir(parents=True)
        assert _scan(runs) == []

    def test_small_files_hashed_large_files_never(self, tmp_path, monkeypatch):
        runs = tmp_path / "runs"
        run = _mkrun(runs, 8, trainlog="tiny log", ggufs=("big.gguf",))
        (run / "fused_model" / "big.gguf").write_bytes(b"z" * 5000)
        monkeypatch.setattr(mod, "SHA_MAX_BYTES", 1024)
        items = {i["kind"]: i for i in _scan(runs)}
        assert items["trainlog"]["sha256"] == hashlib.sha256(b"tiny log").hexdigest()
        assert items["gguf"]["sha256"] is None  # over the cap: never opened

    def test_device_path_clips_at_schema_cap(self, tmp_path):
        # adapters nested deep enough that str(path) > 500 chars
        deep = tmp_path
        for _ in range(3):
            deep = deep / ("d" * 200)
        adapters = deep / "42" / "adapters"
        adapters.mkdir(parents=True)
        (adapters / "w.bin").write_bytes(b"x")
        items = _scan(deep)
        assert len(items) == 1
        assert items[0]["kind"] == "adapter"
        assert len(items[0]["device_path"]) == 500  # clipped, never over the cap
        ArtifactsFrame(type="artifacts", items=items)  # the clipped row validates

    def test_items_validate_against_hub_schema(self, tmp_path):
        runs = tmp_path / "runs"
        _mkrun(runs, 11, adapter_files=1, trainlog="log",
               ggufs=("model.gguf",))
        items = _scan(runs)
        frame = ArtifactsFrame(type="artifacts", items=items)  # raises on drift
        assert len(frame.items) == len(items) == 3


class _RecWS:
    def __init__(self):
        self.sent = []

    async def send(self, raw):
        import json
        self.sent.append(json.loads(raw))


class _Self:
    """Just enough Companion to exercise the unbound _report_artifacts."""

    def __init__(self):
        self.sent = _RecWS()

    async def _send(self, ws, obj):
        import json
        await ws.send(json.dumps(obj))


class TestReport:
    def test_empty_manifest_sends_nothing(self, tmp_path, monkeypatch):
        monkeypatch.setattr(mod, "RUNS_DIR", tmp_path / "empty")
        self_ = _Self()
        asyncio.run(mod.Companion._report_artifacts(self_, self_.sent))
        assert self_.sent.sent == []

    def test_report_sends_artifacts_frame(self, tmp_path, monkeypatch):
        runs = tmp_path / "runs"
        _mkrun(runs, 3, adapter_files=1)
        monkeypatch.setattr(mod, "RUNS_DIR", runs)
        self_ = _Self()
        asyncio.run(mod.Companion._report_artifacts(self_, self_.sent, {3}))
        assert len(self_.sent.sent) == 1
        frame = self_.sent.sent[0]
        assert frame["type"] == "artifacts"
        assert frame["items"][0]["kind"] == "adapter"
        ArtifactsFrame(**frame)  # wire-compatible with the hub schema

    def test_disk_error_is_swallowed_not_fatal(self, tmp_path, monkeypatch):
        runs = tmp_path / "runs"
        _mkrun(runs, 1, trainlog="log")
        monkeypatch.setattr(mod, "RUNS_DIR", runs)
        monkeypatch.setattr(mod, "scan_artifact_items",
                            lambda *a, **k: (_ for _ in ()).throw(OSError("disk")))
        self_ = _Self()
        asyncio.run(mod.Companion._report_artifacts(self_, self_.sent))  # must not raise
        assert self_.sent.sent == []
