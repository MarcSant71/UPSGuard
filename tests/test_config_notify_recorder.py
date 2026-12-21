from __future__ import annotations

import csv
import json
from pathlib import Path

import pytest

from upsguard.config import Config, ConfigError, load
from upsguard.engine import Event, Kind
from upsguard.notify import TelegramError, TelegramNotifier
from upsguard.recorder import Recorder

from .helpers import at, status

ROOT = Path(__file__).resolve().parents[1]


def test_example_config_loads() -> None:
    cfg = load(ROOT / "config.example.toml")
    assert cfg.ups.poll_interval == 5.0
    assert cfg.shutdown.on_battery_minutes == 2.0
    assert cfg.shutdown.min_battery_percent == 20
    assert cfg.shutdown.enabled is False
    assert not cfg.telegram.enabled


def test_unknown_key_is_an_error(tmp_path: Path) -> None:
    path = tmp_path / "c.toml"
    path.write_text("[shutdown]\non_battery_minuts = 2\n", encoding="utf-8")
    with pytest.raises(ConfigError, match="shutdown.on_battery_minuts"):
        load(path)


def test_wrong_type_and_range(tmp_path: Path) -> None:
    path = tmp_path / "c.toml"
    path.write_text('[ups]\npoll_interval = "5"\n', encoding="utf-8")
    with pytest.raises(ConfigError, match="must be float"):
        load(path)
    path.write_text("[shutdown]\nmin_battery_percent = 120\n", encoding="utf-8")
    with pytest.raises(ConfigError, match="between 0 and 100"):
        load(path)


@pytest.mark.parametrize("chat_id, ok", [("123456789", True), ("-1001234567890", True), ("@channel", True),
                                         ("mybotname", False), ("12 34", False)])
def test_chat_id_format(tmp_path: Path, chat_id: str, ok: bool) -> None:
    path = tmp_path / "c.toml"
    path.write_text(f'[telegram]\nchat_id = "{chat_id}"\n', encoding="utf-8")
    if ok:
        assert load(path).telegram.chat_id == chat_id
    else:
        with pytest.raises(ConfigError, match="numeric chat id"):
            load(path)


def test_missing_explicit_file_is_an_error(tmp_path: Path) -> None:
    with pytest.raises(ConfigError):
        load(tmp_path / "nope.toml")


def _telegram_cfg() -> Config:
    cfg = Config()
    cfg.telegram.bot_token = "t"
    cfg.telegram.chat_id = "c"
    cfg.telegram.retry_delay = 0
    cfg.telegram.retries = 3
    return cfg


def test_telegram_prefix_and_retries() -> None:
    sent: list[str] = []
    failures = [TelegramError("down", retryable=True)]

    def sender(settings, text):  # noqa: ANN001
        if failures:
            raise failures.pop()
        sent.append(text)

    notifier = TelegramNotifier(_telegram_cfg().telegram, sender)
    notifier.start()
    notifier.notify("AC failure")
    notifier.close()
    assert sent == ["UPS: AC failure"]


def test_telegram_gives_up_on_permanent_error() -> None:
    calls = []

    def sender(settings, text):  # noqa: ANN001
        calls.append(text)
        raise TelegramError("HTTP 401", retryable=False)

    notifier = TelegramNotifier(_telegram_cfg().telegram, sender)
    notifier.start()
    notifier.notify("x")
    notifier.close()
    assert len(calls) == 1


def test_telegram_disabled_sends_nothing() -> None:
    notifier = TelegramNotifier(Config().telegram, lambda s, t: pytest.fail("sent"))
    notifier.start()
    notifier.notify("x")
    notifier.close()


def test_recorder_status_and_history(tmp_path: Path) -> None:
    rec = Recorder(tmp_path, history_interval=60)
    rec.record(at(0), "ONLINE", status(0), [])
    rec.record(at(5), "ONLINE", status(5), [])  # not due yet
    rec.record(at(10), "ON_BATTERY", status(10, on_battery=True), [Event(Kind.POWER_FAIL, at(10), "AC failure")])
    rec.record(at(15), "COMM_LOST", None, [])

    doc = json.loads((tmp_path / "status.json").read_text(encoding="utf-8"))
    assert doc["state"] == "COMM_LOST" and doc["status"] is None

    rows = list(csv.DictReader(rec.history_path(at(0)).open(encoding="utf-8")))
    assert [r["event"] for r in rows] == ["", "power_fail"]
    assert rows[1]["on_battery"] == "True" and rows[1]["utility_fail"] == "True"
    assert rows[1]["ups_capacity"] == "100"


def test_history_with_old_columns_is_not_mixed(tmp_path: Path) -> None:
    old = tmp_path / f"history-{at(0):%Y-%m}.csv"
    old.write_text("timestamp,state,event\n2026-12-17T11:00:00,ONLINE,\n", encoding="utf-8")
    rec = Recorder(tmp_path, history_interval=60)
    rec.record(at(0), "ONLINE", status(0), [])
    assert rec.history_path(at(0)).name == f"history-{at(0):%Y-%m}-2.csv"
    assert old.read_text(encoding="utf-8").count("\n") == 2  # untouched


def test_status_swap_retries_while_the_file_is_open(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The tray reading status.json at the wrong instant made the swap fail and the service crash."""
    import os

    from upsguard import recorder as recorder_module

    real_replace = os.replace
    calls = []

    def busy_twice(src, dst):  # noqa: ANN001
        calls.append(src)
        if len(calls) <= 2:
            raise PermissionError(5, "Access is denied")
        real_replace(src, dst)

    monkeypatch.setattr(recorder_module.os, "replace", busy_twice)
    monkeypatch.setattr(recorder_module, "REPLACE_PAUSE", 0)
    rec = Recorder(tmp_path, history_interval=60)
    rec.write_status(at(0), "ONLINE", status(0))
    assert len(calls) == 3 and (tmp_path / "status.json").exists()


def test_monitor_keeps_running_when_files_cannot_be_written(tmp_path: Path) -> None:
    import threading

    from upsguard.monitor import Monitor

    cfg = Config()
    cfg.log.data_dir = str(tmp_path)
    monitor = Monitor(cfg)
    monitor.poll = lambda: status(0)  # type: ignore[method-assign]

    def denied(*args, **kwargs):  # noqa: ANN002, ANN003
        raise PermissionError(5, "Access is denied")

    monitor.recorder.record = denied  # type: ignore[method-assign]
    monitor.telegram.notify = lambda message: None  # type: ignore[method-assign]
    monitor.desktop.notify = lambda *args, **kwargs: None  # type: ignore[method-assign]
    cfg.ups.poll_interval = 0.01
    stop = threading.Event()
    timer = threading.Timer(0.1, stop.set)
    timer.start()
    monitor.run(stop)  # returns normally: no exception
    assert monitor.stop_reason == ""


def test_recent_loads_from_the_history(tmp_path: Path) -> None:
    """A restarted service starts with the loads of the last 5 minutes."""
    rec = Recorder(tmp_path, history_interval=60)
    for minute, load in [(0, 30), (10, 5), (11, 8), (12, 6), (13, 7)]:
        rec.record(at(minute * 60), "ONLINE", status(minute * 60, load=load), [])
    assert rec.recent_loads(at(14 * 60)) == [5, 8, 6, 7]  # the 30 % is 14 min old
    assert rec.recent_loads(at(60 * 60)) == []  # the PC was off for a long time
    assert Recorder(tmp_path / "empty", history_interval=60).recent_loads(at(0)) == []


def test_recent_loads_read_only_the_end_of_a_big_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from upsguard import recorder as recorder_module

    monkeypatch.setattr(recorder_module, "TAIL_BYTES", 600)
    rec = Recorder(tmp_path, history_interval=60)
    for minute in range(40):
        rec.record(at(minute * 60), "ONLINE", status(minute * 60, load=minute % 10), [])
    assert rec.recent_loads(at(40 * 60)) == [5, 6, 7, 8, 9]


def test_settings_window_records_who_saved(tmp_path) -> None:
    """The service logs which Windows user saved the settings (a PC may have several)."""
    import datetime as dt

    from upsguard.config import Config, load, save, saved_by

    path = tmp_path / "config.toml"
    save(Config(), path, saved_by="PC\\ana")
    assert load(path) == Config()  # the record is only a comment
    assert saved_by(path) == "PC\\ana"
    assert saved_by(path, now=dt.datetime.now() + dt.timedelta(minutes=10)) == ""  # edited by hand since?
    save(Config(), path)
    assert saved_by(path) == ""
    assert saved_by(tmp_path / "missing.toml") == ""


def test_reload_log_names_who_saved(tmp_path, caplog) -> None:
    import datetime as dt
    import logging

    from upsguard.config import Config
    from upsguard.monitor import Monitor

    cfg = Config()
    cfg.log.data_dir = str(tmp_path)
    monitor = Monitor(cfg, ups=object())  # type: ignore[arg-type]
    new = Config()
    new.log.data_dir = str(tmp_path)
    new.ups.poll_interval = 3.0
    with caplog.at_level(logging.INFO, logger="upsguard.monitor"):
        monitor.request_reload(new, "PC\\ana")
        monitor._apply_pending(dt.datetime.now())
    assert "configuration reloaded (saved by PC\\ana): ups.poll_interval 5.0 -> 3.0" in caplog.text
