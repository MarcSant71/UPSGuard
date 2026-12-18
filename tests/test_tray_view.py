"""Tray icon contents (colour, tooltip, status text) from status.json."""

from __future__ import annotations

import datetime as dt

from upsguard.tray_view import TOOLTIP_MAX, View, make_view, status_text

NOW = dt.datetime(2026, 12, 17, 14, 0, 0)


def doc(state: str = "ONLINE", age: float = 2, **status: object) -> dict:
    base = {
        "load_percent": 8, "battery_state": "charged", "battery_voltage": 81.7, "input_voltage": 112.0,
        "input_frequency": 60.0, "output_voltage": 110.0, "output_frequency": 60.0, "temperature": 28.0,
        "warnings": [], "fault": None,
    }  # fmt: skip
    base.update(status)
    return {
        "updated": (NOW - dt.timedelta(seconds=age)).isoformat(timespec="seconds"),
        "state": state,
        "battery": {"percent": 100, "runtime_minutes": 169, "text": "x"},
        "status": base,
    }


def test_online_is_green_with_battery_and_load() -> None:
    view = make_view(doc(), NOW, "running")
    assert view.icon == "online"
    assert view.tooltip == "UPS: Mains power (On Line)\nBattery: 100% (~2h49min)\nLoad: 8%"
    assert len(view.tooltip) <= TOOLTIP_MAX


def test_states_and_colours() -> None:
    assert make_view(doc("ON_BATTERY", battery_state="discharging"), NOW, "running").icon == "battery"
    assert make_view(doc("SHUTDOWN"), NOW, "running").icon == "alert"
    assert make_view(doc("COMM_LOST"), NOW, "running").icon == "unknown"
    assert make_view(doc(warnings=["fan locked"]), NOW, "running").icon == "battery"


def test_service_problems_are_grey() -> None:
    assert make_view(doc(), NOW, None).icon == "unknown"
    assert make_view(doc(), NOW, "stopped").icon == "unknown"
    assert make_view(None, NOW, "running").icon == "unknown"
    assert make_view(doc(age=120), NOW, "running").icon == "unknown"  # service not updating
    assert make_view({"updated": "garbage"}, NOW, "running").icon == "unknown"


def test_long_tooltip_is_cut() -> None:
    view = View("battery", "x", ("w" * 200,))
    assert len(view.tooltip) == TOOLTIP_MAX and view.tooltip.endswith("…")


def test_status_text_has_the_readings() -> None:
    d = doc()
    text = status_text(make_view(d, NOW, "running"), d)
    assert "112 V" in text and "81.7 V" in text and "13:59:58" in text


def test_tooltip_in_portuguese() -> None:
    from upsguard.i18n import set_language

    set_language("pt")
    try:
        view = make_view(doc(), NOW, "running")
        assert view.tooltip == "UPS: Rede elétrica (On Line)\nBateria: 100% (~2h49min)\nConsumo: 8%"
        assert make_view(doc(), NOW, "stopped").tooltip == "UPSGuard: Serviço parado"
    finally:
        set_language("en")


def test_short_runtime() -> None:
    from upsguard.tray_view import short_runtime

    assert short_runtime(38) == "~38 min" and short_runtime(129) == "~2h09min"


def test_status_text_shows_the_running_version() -> None:
    """The service's version (from status.json); the tray's own one when there is none."""
    from upsguard import __version__
    from upsguard.tray_view import View, status_text

    view = View("green", "headline", [])
    assert status_text(view, {"updated": "2026-12-18T14:32:04", "version": "9.9.9"}).splitlines()[-2:] == [
        "Updated at 14:32:04", "UPSGuard 9.9.9"]
    assert status_text(view, None).splitlines()[-1] == f"UPSGuard {__version__}"
