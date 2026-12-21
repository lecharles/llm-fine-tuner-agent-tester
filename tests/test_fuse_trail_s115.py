"""S115 (#46): the fuse paper trail on the companion side, on the VPS.

Issue #46 is "fuse fails with nothing to diagnose". The backend train path got
its half long ago (b99776d: export.py writes fused_model/fuse.log, runner.py
appends its tail); the BRIDGE fuse door (S113) left three gaps this slice
closes — a pre-subprocess failure wrote no log at all, a timeout lost the
captured partial output past the generic job handler, and the failure detail
was a one-line RuntimeError instead of the mlx reason living in fuse.log.

These tests drive `Companion.job_fuse` (and the module-level helpers) against
recording fake websockets + a faked subprocess.run — zero sockets, zero mlx,
zero ollama. The pins are exactly the promises the slice makes:

  1. every terminal outcome (ok / failed / timeout) appends ONE delimited
     attempt block to <run dir>/fuse-attempts.log and reports its path;
  2. the export-side fuse.log tail rides in the failure detail (bounded);
  3. TimeoutExpired is caught IN job_fuse — the partial output is not lost;
  4. a failed record write never costs the user the job result (fire-and-
     forget, the S110 rule);
  5. the success frame keeps its S50/S113 shape (run_id + data) — the new
     "log" key is purely additive.
"""

import asyncio
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SPEC_PATH = ROOT / "companion" / "companion.py"


def _load_companion():
    spec = importlib.util.spec_from_file_location("companion_s115", SPEC_PATH)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


mod = _load_companion()


class RecWS:
    """Recording fake websocket (S52/S110 pattern)."""

    def __init__(self):
        self.sent = []

    async def send(self, raw):
        self.sent.append(json.loads(raw))


class FakeProc:
    def __init__(self, returncode=0, stdout="", stderr=""):
        self.returncode = returncode
        self.stdout = stdout
        self.stderr = stderr


def _companion(tmp_path, monkeypatch, *, run_side_effect=None, run_return=None):
    """A Companion wired for job_fuse: backend up, mlx present, disk in tmp."""
    monkeypatch.setattr(mod, "RUNS_DIR", tmp_path / "_training_runs")
    c = mod.Companion("wss://hub.invalid/ws", "tok", "test-mac",
                      start_backend=False)

    async def _up():
        return True

    monkeypatch.setattr(c, "ensure_local_backend", _up)
    monkeypatch.setattr(mod, "probe_capabilities", lambda: {"mlx_lm": True})
    monkeypatch.setattr(mod, "backend_python", lambda: sys.executable)

    c.calls = []

    def fake_run(*a, **k):
        c.calls.append(k)
        if run_side_effect:
            raise run_side_effect
        return run_return

    monkeypatch.setattr(mod.subprocess, "run", fake_run)
    return c, RecWS()


def _frames(ws):
    return ws.sent


def _result_frame(ws):
    frames = [f for f in _frames(ws) if f["type"] == "result"]
    assert len(frames) == 1, "exactly one result frame per job"
    return frames[0]


# ---------- helpers ----------

class TestRecord:
    def test_block_shape_and_labels(self, tmp_path, monkeypatch):
        monkeypatch.setattr(mod, "RUNS_DIR", tmp_path)
        path = mod._record_fuse_attempt(
            7, outcome="failed", stdout="ERROR boom", stderr="Traceback…",
            note="returncode 1")
        assert path.endswith("_training_runs/7/fuse-attempts.log") or path.endswith(
            str(Path("7") / "fuse-attempts.log"))
        text = Path(path).read_text()
        assert "===== fuse failed ·" in text
        assert "--- note ---\nreturncode 1" in text
        assert "--- stdout ---\nERROR boom" in text
        assert "--- stderr ---\nTraceback…" in text

    def test_appends_one_block_per_attempt(self, tmp_path, monkeypatch):
        monkeypatch.setattr(mod, "RUNS_DIR", tmp_path)
        mod._record_fuse_attempt(7, outcome="failed", stdout="a", stderr="")
        mod._record_fuse_attempt(7, outcome="ok", stdout="b", stderr="")
        text = (tmp_path / "7" / "fuse-attempts.log").read_text()
        assert text.count("===== fuse ") == 2
        assert "fuse failed" in text and "fuse ok" in text

    def test_streams_clipped_not_lost(self, tmp_path, monkeypatch):
        monkeypatch.setattr(mod, "RUNS_DIR", tmp_path)
        big = "x" * (mod.FUSE_STREAM_CLIP_CHARS + 5000)
        mod._record_fuse_attempt(7, outcome="failed", stdout=big, stderr="")
        text = (tmp_path / "7" / "fuse-attempts.log").read_text()
        assert "[clipped]" in text
        assert len(text) < len(big) + 2000  # bounded, marker present

    def test_rotation_keeps_one_generation(self, tmp_path, monkeypatch):
        runs = tmp_path / "runs"
        monkeypatch.setattr(mod, "RUNS_DIR", runs)
        d = runs / "7"
        d.mkdir(parents=True)
        (d / mod.FUSE_ATTEMPT_LOG).write_text("y" * (mod.FUSE_ATTEMPT_MAX_BYTES + 10))
        mod._record_fuse_attempt(7, outcome="ok", stdout="fresh", stderr="")
        assert (d / (mod.FUSE_ATTEMPT_LOG + ".1")).exists()  # old gen kept, once
        text = (d / mod.FUSE_ATTEMPT_LOG).read_text()
        assert "fresh" in text and "yyyy" not in text[:50]

    def test_unwritable_trail_returns_empty_never_raises(self, tmp_path, monkeypatch):
        # RUNS_DIR points THROUGH a file — mkdir can only fail.
        blocker = tmp_path / "blocker"
        blocker.write_text("not a dir")
        monkeypatch.setattr(mod, "RUNS_DIR", blocker / "sub")
        assert mod._record_fuse_attempt(7, outcome="failed",
                                        stdout="x", stderr="y") == ""

    def test_read_tail_absent_and_present(self, tmp_path):
        assert mod._read_fuse_tail(tmp_path) == ""
        fused = tmp_path / "fused_model"
        fused.mkdir()
        (fused / "fuse.log").write_text("Loading…\nError: metal out of memory\n")
        assert "metal out of memory" in mod._read_fuse_tail(tmp_path)
        (fused / "fuse.log").write_text("   \n  ")  # whitespace = no tail
        assert mod._read_fuse_tail(tmp_path) == ""


# ---------- job_fuse integration ----------

class TestJobFuse:
    def test_success_keeps_shape_and_adds_log(self, tmp_path, monkeypatch):
        c, ws = _companion(tmp_path, monkeypatch, run_return=FakeProc(
            0, 'RESULT{"gguf_path": "/x/fused_model", "size_mb": 12}', ""))
        asyncio.run(c.job_fuse(ws, "j1", {"run_id": 7}))
        res = _result_frame(ws)
        assert res["ok"] is True
        assert res["data"]["run_id"] == 7          # S50/S113 contract
        assert res["data"]["size_mb"] == 12        # S113 done-line reader
        log = res["data"]["log"]
        assert log and log.endswith("7/fuse-attempts.log")
        text = Path(log).read_text()
        assert "===== fuse ok" in text and "returncode 0" in text
        # frame order: exactly one fusing event, then the result (nothing else)
        kinds = [f["type"] for f in _frames(ws)]
        assert kinds == ["event", "result"]
        assert c.calls[0]["timeout"] == mod.FUSE_TIMEOUT_S  # the named cap is in play

    def test_failure_merges_fuse_log_tail(self, tmp_path, monkeypatch):
        runs = tmp_path / "_training_runs"
        fused = runs / "7" / "fused_model"
        fused.mkdir(parents=True)
        (fused / "fuse.log").write_text(
            "mlx_lm.fuse starting\n" + "progress…" * 300
            + "\nError: [metal::allocator] not enough free device memory\n")
        c, ws = _companion(tmp_path, monkeypatch, run_return=FakeProc(
            1, "ERROR\nTraceback...\nRuntimeError: mlx_lm.fuse exited with code 1\n",
            "ignored"))
        asyncio.run(c.job_fuse(ws, "j1", {"run_id": 7}))
        res = _result_frame(ws)
        assert res["ok"] is False
        detail = res["data"]["detail"]
        assert "--- fuse.log tail ---" in detail
        assert "not enough free device memory" in detail   # the real reason
        assert len(detail) <= 500                          # the hub's cap, honored here
        assert res["data"]["log"].endswith("fuse-attempts.log")
        assert "fuse failed" in Path(res["data"]["log"]).read_text()

    def test_pre_subprocess_failure_still_leaves_trail(self, tmp_path, monkeypatch):
        # FUSE_SCRIPT raises before export_gguf runs → no fused_model/fuse.log.
        c, ws = _companion(tmp_path, monkeypatch, run_return=FakeProc(
            1, "ERROR\nTraceback...\nRuntimeError: no adapter dir at /x — train first\n",
            ""))
        asyncio.run(c.job_fuse(ws, "j1", {"run_id": 9}))
        res = _result_frame(ws)
        assert res["ok"] is False
        assert "no adapter dir" in res["data"]["detail"]
        assert "--- fuse.log tail ---" not in res["data"]["detail"]
        p = tmp_path / "_training_runs" / "9" / "fuse-attempts.log"
        assert p.exists()  # the dir was created for the record, not the model

    def test_timeout_is_caught_and_partial_output_recorded(self, tmp_path, monkeypatch):
        boom = subprocess.TimeoutExpired(["python", "-c", "..."], 3600,
                                         output=b"Loading base model...\nhang here",
                                         stderr=b"")
        c, ws = _companion(tmp_path, monkeypatch, run_side_effect=boom)
        asyncio.run(c.job_fuse(ws, "j1", {"run_id": 11}))
        res = _result_frame(ws)
        assert res["ok"] is False
        assert "timed out" in res["data"]["detail"]
        text = Path(res["data"]["log"]).read_text()
        assert "===== fuse timeout" in text
        assert "hang here" in text  # the partial output survived to the record

    def test_record_write_failure_never_eats_the_result(self, tmp_path, monkeypatch):
        blocker = tmp_path / "_training_runs"
        blocker.write_text("file where a dir must be")  # every log write fails
        c, ws = _companion(tmp_path, monkeypatch, run_return=FakeProc(
            0, 'RESULT{"size_mb": 3}', ""))
        asyncio.run(c.job_fuse(ws, "j1", {"run_id": 7}))
        res = _result_frame(ws)
        assert res["ok"] is True                       # the job result survives
        assert res["data"]["log"] == ""                # and says so honestly
        kinds = [f["type"] for f in _frames(ws)]
        assert kinds[:2] == ["event", "result"]        # no artifacts frame: empty scan

    def test_bad_run_id_sends_result_no_files(self, tmp_path, monkeypatch):
        c, ws = _companion(tmp_path, monkeypatch, run_return=FakeProc(0, "RESULT{}", ""))
        asyncio.run(c.job_fuse(ws, "j1", {"run_id": "seven"}))
        res = _result_frame(ws)
        assert res["ok"] is False and "payload.run_id" in res["data"]["detail"]
        assert not (tmp_path / "_training_runs").exists()
        assert c.calls == []  # the gate precedes any subprocess spawn
