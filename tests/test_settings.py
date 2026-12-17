"""Settings: writing config.toml, the form <-> config conversion, Telegram chat detection."""

from __future__ import annotations

from pathlib import Path

import pytest

from upsguard import notify
from upsguard.config import Config, ConfigError, dumps, load, save
from upsguard.settings_gui import FIELDS, config_to_form, form_to_config


def test_dumps_round_trip_with_awkward_strings(tmp_path: Path) -> None:
    cfg = Config()
    cfg.shutdown.nas_script = r"C:\Scripts\it's \"here\".bat"
    cfg.telegram.prefix = 'UPS "casa"'
    cfg.telegram.chat_id = "-1001234"
    cfg.battery.capacity_ah = 7.5
    path = tmp_path / "config.toml"
    save(cfg, path)
    assert load(path) == cfg
    assert dumps(load(path)) == path.read_text(encoding="utf-8")


def test_save_refuses_invalid_and_keeps_old_file(tmp_path: Path) -> None:
    path = tmp_path / "config.toml"
    save(Config(), path)
    before = path.read_text(encoding="utf-8")
    bad = Config()
    bad.shutdown.warning_seconds = 9999
    with pytest.raises(ConfigError):
        save(bad, path)
    assert path.read_text(encoding="utf-8") == before
    assert not (tmp_path / "config.toml.new").exists()


def _form(**changes: object) -> dict[str, object]:
    form = {k: (v if isinstance(v, bool) else str(v)) for k, v in config_to_form(Config()).items()}
    form.update(changes)
    return form


def test_form_covers_every_field_once() -> None:
    names = [f.name for f in FIELDS]
    assert len(names) == len(set(names))
    assert "log.data_dir" not in names  # the service decides where its data goes


def test_form_to_config_parses_brazilian_decimals_and_keeps_the_rest() -> None:
    base = Config()
    base.log.data_dir = r"D:\custom"
    cfg = form_to_config(
        _form(**{"shutdown.on_battery_minutes": "2,5", "battery.capacity_ah": " 7,2 ", "shutdown.enabled": True}),
        base,
    )
    assert cfg.shutdown.on_battery_minutes == 2.5 and cfg.battery.capacity_ah == 7.2
    assert cfg.shutdown.enabled is True
    assert cfg.log.data_dir == r"D:\custom"
    assert base.shutdown.on_battery_minutes == 2.0  # the base is not modified


@pytest.mark.parametrize(
    ("name", "value"),
    [("shutdown.min_battery_percent", "abc"), ("shutdown.min_battery_percent", "20.5"), ("ups.poll_interval", "")],
)
def test_form_to_config_rejects_bad_numbers(name: str, value: str) -> None:
    with pytest.raises(ConfigError):
        form_to_config(_form(**{name: value}), Config())


def test_form_to_config_validates_combinations() -> None:
    with pytest.raises(ConfigError):
        form_to_config(_form(**{"telegram.chat_id": "marcsantupsbot"}), Config())


def test_detect_chats_newest_first(monkeypatch: pytest.MonkeyPatch) -> None:
    reply = {
        "ok": True,
        "result": [
            {"message": {"chat": {"id": 111, "first_name": "Ana"}}},
            {"message": {"chat": {"id": 222, "first_name": "Bia", "last_name": "S", "username": "bia"}}},
            {"message": {"chat": {"id": 111, "first_name": "Ana"}}},
            {"edited_message": {}},
        ],
    }
    calls: list[str] = []

    def fake(token: str, method: str, payload: dict, timeout: float) -> dict:
        calls.append(method)
        return reply

    monkeypatch.setattr(notify, "_telegram_call", fake)
    assert notify.detect_chats("t") == [("111", "Ana"), ("222", "Bia S (@bia)")]
    assert calls == ["getUpdates"]
