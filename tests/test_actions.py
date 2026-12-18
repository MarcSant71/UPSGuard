from __future__ import annotations

import subprocess
import threading
from pathlib import Path

import pytest

from upsguard.actions import SHUTDOWN_REASON, ShutdownActions
from upsguard.config import Config
from upsguard.engine import Event, Kind
from upsguard.monitor import Monitor

from .helpers import at


class FakeProc:
    pid = 4242

    def __init__(self, code: int = 0) -> None:
        self.code = code
        self.killed = False

    def wait(self, timeout: float | None = None) -> int:
        return self.code

    def kill(self) -> None:
        self.killed = True


class Recorder:
    """Stands in for subprocess.run / subprocess.Popen."""

    def __init__(self, returncode: int = 0) -> None:
        self.runs: list[list[str]] = []
        self.spawns: list[list[str]] = []
        self.returncode = returncode

    def run(self, args, **kwargs):  # noqa: ANN001
        self.runs.append(args)
        return subprocess.CompletedProcess(args, self.returncode, "", "denied" if self.returncode else "")

    def spawn(self, args, **kwargs):  # noqa: ANN001
        self.spawns.append(args)
        return FakeProc()


@pytest.fixture
def script(tmp_path: Path) -> Path:
    path = tmp_path / "nas_shutdown.bat"
    path.write_text("@echo off\r\necho hi\r\n", encoding="ascii")
    return path


def make(tmp_path: Path, script: Path | None, enabled: bool = True, returncode: int = 0):
    cfg = Config()
    cfg.log.data_dir = str(tmp_path)
    cfg.shutdown.enabled = enabled
    cfg.shutdown.nas_script = str(script) if script else ""
    rec = Recorder(returncode)
    return cfg, rec, ShutdownActions(cfg, run=rec.run, spawn=rec.spawn)


def test_dry_run_runs_nothing(tmp_path: Path, script: Path) -> None:
    _, rec, actions = make(tmp_path, script, enabled=False)
    assert actions.dry_run
    assert actions.shutdown("2m00s on battery") == []
    assert rec.runs == [] and rec.spawns == []


def test_shutdown_runs_script_then_windows_countdown(tmp_path: Path, script: Path) -> None:
    _, rec, actions = make(tmp_path, script)
    assert actions.shutdown("2m00s on battery") == []
    assert rec.spawns[0][1:] == ["/c", str(script)]
    cmd = rec.runs[0]
    assert Path(cmd[0]).name == "shutdown.exe"
    assert cmd[1:5] == ["/s", "/t", "60", "/d"] and cmd[5] == SHUTDOWN_REASON
    assert "/f" not in cmd  # implied by /t > 0
    assert "2m00s on battery" in cmd[-1]
    assert actions.nas_script_started and actions.windows_shutdown_pending
    assert "nas_shutdown.bat" in (tmp_path / "shutdown_script.log").read_text(encoding="utf-8")


def test_immediate_shutdown_forces(tmp_path: Path, script: Path) -> None:
    cfg, rec, actions = make(tmp_path, script)
    cfg.shutdown.warning_seconds = 0
    actions.shutdown("battery at 20%")
    assert rec.runs[0][1:4] == ["/s", "/f", "/t"]


def test_missing_script_still_shuts_windows_down(tmp_path: Path) -> None:
    _, rec, actions = make(tmp_path, tmp_path / "nope.bat")
    problems = actions.shutdown("x")
    assert problems == [f"could not run {tmp_path / 'nope.bat'}"]
    assert rec.spawns == [] and len(rec.runs) == 1


def test_windows_refusing_is_reported(tmp_path: Path) -> None:
    _, _, actions = make(tmp_path, None, returncode=1)
    assert actions.shutdown("x") == ["Windows refused the shutdown command"]
    assert not actions.windows_shutdown_pending


def test_cancel_aborts_countdown_and_mentions_nas(tmp_path: Path, script: Path) -> None:
    _, rec, actions = make(tmp_path, script)
    actions.shutdown("x")
    notes = actions.cancel()
    assert rec.runs[-1][1:] == ["/a"]
    assert notes == ["Windows shutdown cancelled", "the shutdown script had already run (turn back on what it shut down)"]
    assert actions.cancel() == []  # nothing left to cancel


def test_cancel_with_nothing_pending(tmp_path: Path) -> None:
    _, rec, actions = make(tmp_path, None)
    assert actions.cancel() == []
    assert rec.runs == []


class FakeActions:
    def __init__(self, dry_run: bool) -> None:
        self.dry_run = dry_run
        self.nas_script_started = False
        self.calls: list[str] = []

    def shutdown(self, reason: str) -> list[str]:
        self.calls.append(f"shutdown:{reason}")
        self.nas_script_started = not self.dry_run
        return []

    def cancel(self) -> list[str]:
        self.calls.append("cancel")
        return ["Windows shutdown cancelled"]


@pytest.mark.parametrize("dry_run", [True, False])
def test_monitor_dispatch_runs_actions_and_notifies(tmp_path: Path, dry_run: bool) -> None:
    cfg = Config()
    cfg.log.data_dir = str(tmp_path)
    cfg.desktop.enabled = False
    actions = FakeActions(dry_run)
    monitor = Monitor(cfg, ups=object(), actions=actions)  # type: ignore[arg-type]
    sent: list[str] = []
    monitor.telegram.notify = sent.append  # type: ignore[method-assign]

    monitor.dispatch([Event(Kind.SHUTDOWN, at(0), "Shutting down the PC - 2m00s on battery", "2m00s on battery")])
    monitor.dispatch([Event(Kind.SHUTDOWN_CANCELLED, at(9), "PC shutdown cancelled: power restored")])

    assert actions.calls == ["shutdown:2m00s on battery", "cancel"]
    if dry_run:
        assert sent[0].endswith("[test: nothing was run]")
    else:
        assert sent[0].endswith(". Windows shuts down in 60 s; shutdown script started")
    assert sent[1] == "PC shutdown cancelled: power restored. Windows shutdown cancelled"


class SlowProc(FakeProc):
    def wait(self, timeout: float | None = None) -> int:
        raise subprocess.TimeoutExpired("cmd", timeout or 0)


@pytest.mark.parametrize(
    ("proc", "expected"),
    [(FakeProc(0), None), (FakeProc(1), "(code 1)"), (SlowProc(), "did not finish within 60 s")],
)
def test_script_failure_is_reported(tmp_path: Path, script: Path, proc: FakeProc, expected: str | None) -> None:
    cfg, rec, _ = make(tmp_path, script)
    actions = ShutdownActions(cfg, run=rec.run, spawn=lambda *a, **k: proc)
    reported: list[str] = []
    actions.on_script_problem = reported.append
    actions.shutdown("2m00s on battery")
    for thread in threading.enumerate():
        if thread.name == "nas-script":
            thread.join(5)
    if expected is None:
        assert reported == []
    else:
        assert len(reported) == 1 and expected in reported[0] and "should shut down" in reported[0]
    assert proc.killed is isinstance(proc, SlowProc)


def test_monitor_sends_script_failure_to_telegram_and_screen(tmp_path: Path) -> None:
    cfg = Config()
    cfg.log.data_dir = str(tmp_path)
    monitor = Monitor(cfg, ups=object())  # type: ignore[arg-type]
    sent: list[str] = []
    shown: list[tuple[str, str]] = []
    monitor.telegram.notify = sent.append  # type: ignore[method-assign]
    monitor.desktop.notify = lambda text, title="", info=False: shown.append((text, title))  # type: ignore[method-assign]
    monitor.actions.on_script_problem("failed")
    assert sent == ["failed"]
    assert shown == [("failed", "UPSGuard - Shutdown Script Failed")]
