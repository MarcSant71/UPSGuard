"""Service support: reload, stop reason, script permission check, service config."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from upsguard import service
from upsguard.actions import ShutdownActions
from upsguard.config import DATA_DIR, PROGRAM_DATA, Config, load
from upsguard.engine import Engine, Kind
from upsguard.monitor import Monitor

from .helpers import at
from .test_actions import Recorder

windows_only = pytest.mark.skipif(sys.platform != "win32", reason="Windows permissions")


class NoUps:
    def open(self) -> None:
        raise OSError("no UPS in tests")

    def close(self) -> None:
        pass


def test_unsafe_script_is_refused_but_windows_still_shuts_down(tmp_path: Path) -> None:
    script = tmp_path / "nas.bat"
    script.write_text("@echo off\r\n", encoding="ascii")
    cfg = Config()
    cfg.log.data_dir = str(tmp_path)
    cfg.shutdown.enabled = True
    cfg.shutdown.nas_script = str(script)
    rec = Recorder()
    actions = ShutdownActions(cfg, run=rec.run, spawn=rec.spawn, check_script=lambda p: f"{p} is writable")
    problems = actions.shutdown("x")
    assert problems == [f"script NOT run: {script} is writable"]
    assert rec.spawns == [] and len(rec.runs) == 1
    assert not actions.nas_script_started


def test_safe_script_runs(tmp_path: Path) -> None:
    script = tmp_path / "nas.bat"
    script.write_text("@echo off\r\n", encoding="ascii")
    cfg = Config()
    cfg.log.data_dir = str(tmp_path)
    cfg.shutdown.enabled = True
    cfg.shutdown.nas_script = str(script)
    rec = Recorder()
    actions = ShutdownActions(cfg, run=rec.run, spawn=rec.spawn, check_script=lambda p: None)
    assert actions.shutdown("x") == []
    assert len(rec.spawns) == 1


def test_stop_reason_in_message() -> None:
    engine = Engine(Config())
    (event,) = engine.stop(at(0), "Windows is shutting down")
    assert event.kind is Kind.STOPPED and event.message == "Monitoring stopped: Windows is shutting down"
    assert engine.stop(at(0))[0].message == "Monitoring stopped"


def test_reload_applies_new_settings_but_keeps_data_dir(tmp_path: Path) -> None:
    cfg = Config()
    cfg.log.data_dir = str(tmp_path)
    monitor = Monitor(cfg, ups=NoUps())
    new = Config()
    new.log.data_dir = str(tmp_path / "elsewhere")
    new.ups.poll_interval = 10
    new.shutdown.on_battery_minutes = 3
    monitor.request_reload(new)
    monitor._apply_pending(at(0))
    assert monitor.cfg is new and monitor.engine.cfg is new and monitor.actions.cfg is new
    assert monitor.cfg.ups.poll_interval == 10
    assert monitor.cfg.data_dir == tmp_path  # the open log/history files stay where they are
    monitor._apply_pending(at(1))  # nothing pending: no change
    assert monitor.cfg is new


def test_service_config_uses_program_data(tmp_path: Path) -> None:
    path = tmp_path / "config.toml"
    path.write_text('[log]\ndata_dir = "data"\n', encoding="utf-8")
    assert service.load_service_config(path).data_dir == DATA_DIR


def test_starter_config_enables_shutdown(tmp_path: Path) -> None:
    path = tmp_path / "config.toml"
    path.write_text(service.STARTER_CONFIG, encoding="utf-8")
    cfg = load(path)
    assert cfg.shutdown.enabled and cfg.shutdown.on_battery_minutes == 2


@windows_only
def test_system_file_is_safe() -> None:
    from upsguard.winsec import script_problem

    assert script_problem(r"C:\Windows\System32\cmd.exe") is None


@windows_only
def test_user_file_is_not_safe(tmp_path: Path) -> None:
    from upsguard.winsec import script_problem

    script = tmp_path / "nas.bat"  # in the user's temp folder: the user can change it
    script.write_text("@echo off\r\n", encoding="ascii")
    problem = script_problem(str(script))
    assert problem is not None and "non-administrators" in problem


def test_missing_script_is_reported() -> None:
    from upsguard.winsec import script_problem

    assert "not found" in (script_problem(r"C:\no\such\file.bat") or "")


def test_changed_settings_hides_the_token() -> None:
    from upsguard.monitor import changed_settings

    old, new = Config(), Config()
    new.telegram.bot_token = "123:secret"
    new.telegram.heartbeat_time = "09:05"
    changes = changed_settings(old, new)
    assert changes == ["telegram.bot_token changed", "telegram.heartbeat_time '09:00' -> '09:05'"]
    assert not any("secret" in c for c in changes)
    assert changed_settings(old, Config()) == []


def test_commands_of_the_embedded_python(monkeypatch, tmp_path) -> None:
    """Installed on the official Python renamed upsguard.exe / upsguardw.exe: '-m upsguard'."""
    from upsguard import service

    for name in ("upsguard.exe", "upsguardw.exe"):
        (tmp_path / name).write_bytes(b"")
    monkeypatch.delattr(service.sys, "frozen", raising=False)
    for running in ("upsguard.exe", "upsguardw.exe"):
        monkeypatch.setattr(service.sys, "executable", str(tmp_path / running))
        assert service.program_command() == [str(tmp_path / "upsguard.exe"), "-m", "upsguard"]
        assert service.gui_command() == [str(tmp_path / "upsguardw.exe"), "-m", "upsguard"]


def test_old_data_moves_into_data_folder(tmp_path) -> None:
    """0.1.x kept everything in ProgramData\\UPSGuard; 0.2 keeps it in Data\\ (Scripts\\ beside)."""
    from upsguard import service

    for name in ("config.toml", "config.toml.bak", "status.json", "upsguard.log", "upsguard.log.1",
                 "history-2026-12.csv", "nas_shutdown.log", "other.txt"):
        (tmp_path / name).write_text(name, encoding="utf-8")
    data = tmp_path / "Data"
    data.mkdir()
    (data / "status.json").write_text("newer", encoding="utf-8")
    moved = service.move_old_data(tmp_path, data)
    assert sorted(moved) == sorted(["config.toml", "config.toml.bak", "upsguard.log", "upsguard.log.1",
                                    "history-2026-12.csv", "nas_shutdown.log",
                                    "nas_shutdown.log -> shutdown_script.log"])
    assert (data / "shutdown_script.log").read_text(encoding="utf-8") == "nas_shutdown.log"
    assert (data / "config.toml").read_text(encoding="utf-8") == "config.toml"
    assert (data / "status.json").read_text(encoding="utf-8") == "newer"  # never overwritten
    assert (tmp_path / "other.txt").exists() and not (tmp_path / "config.toml").exists()


def test_script_log_renamed_inside_data(tmp_path) -> None:
    """0.2.2 renamed Data\\nas_shutdown.log to shutdown_script.log, never over a newer one."""
    from upsguard import service

    data = tmp_path / "Data"
    data.mkdir()
    (data / "nas_shutdown.log").write_text("old", encoding="utf-8")
    assert service.move_old_data(tmp_path, data) == ["nas_shutdown.log -> shutdown_script.log"]
    assert (data / "shutdown_script.log").read_text(encoding="utf-8") == "old"
    (data / "nas_shutdown.log").write_text("stray", encoding="utf-8")
    assert service.move_old_data(tmp_path, data) == []
