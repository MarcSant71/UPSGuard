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
