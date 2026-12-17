from __future__ import annotations

import pytest

from upsguard.battery import BatteryTracker, runtime_minutes
from upsguard.config import BatterySettings
from upsguard.status import estimate_charge

from .helpers import CHARGING_V, DISCHARGE_V, FLOAT_V, status


@pytest.mark.parametrize(
    "volts, percent",
    [(12.75, 100), (12.70, 100), (12.50, 90), (12.06, 50), (11.58, 20), (11.0, 6), (10.5, 0), (9.0, 0)],
)
def test_estimate_charge(volts: float, percent: int) -> None:
    assert estimate_charge(volts) == percent


def test_measured_voltages() -> None:
    on_battery = status(on_battery=True)
    assert on_battery.volts_per_battery == pytest.approx(DISCHARGE_V / 6)
    assert on_battery.battery_state == "discharging"
    assert on_battery.battery_percent == 100  # the UPS said 99 -> 71 % at this voltage
    assert status(battery_v=FLOAT_V).battery_state == "charged"
    assert status(battery_v=CHARGING_V).battery_state == "charging"
    assert status().battery_percent is None  # never from the charger voltage


def test_runtime_is_the_ups_figure_like_viewpower() -> None:
    assert runtime_minutes(100, status(on_battery=True, runtime=296), BatterySettings()) == 296


def test_runtime_computed_only_without_the_ups_figure() -> None:
    # TS Shara rates 4 h 30 min - 5 h at 90 W; 90 W of 2700 W is 3.3 % load
    settings = BatterySettings()
    full = status(on_battery=True, load=3, runtime=None)  # 81 W
    assert 270 <= runtime_minutes(100, full, settings) <= 330
    heavy = status(on_battery=True, load=50, runtime=None)
    assert runtime_minutes(100, heavy, settings) < 30
    assert runtime_minutes(None, full, settings) is None


def _seen(t: BatteryTracker, st):  # noqa: ANN001, ANN202
    t.observe(st)
    return t.percent(st)


def test_on_line_shows_the_ups_figure_like_viewpower() -> None:
    """The real outage at 13:15: the UPS's figure 77 before, 76 at the end, then rising
    (shown as is, on line and on battery)."""
    settings = BatterySettings()
    t = BatteryTracker()
    assert _seen(t, status(capacity=77)) == 77
    assert t.describe(status(capacity=77), settings).startswith("battery 77%, ~")
    on_battery = status(on_battery=True, battery_v=75.7, capacity=76)
    assert _seen(t, on_battery) == 76
    assert _seen(t, status(battery_v=CHARGING_V, capacity=78)) == 78
    assert t.describe(status(battery_v=CHARGING_V, capacity=78), settings).startswith("battery 78% (charging), ~")
    assert _seen(t, status(battery_v=FLOAT_V, capacity=80)) == 80


def test_without_the_ups_figure() -> None:
    settings = BatterySettings()
    t = BatteryTracker()
    no_figure = status(battery_v=CHARGING_V, capacity=None, runtime=None)
    assert _seen(t, no_figure) is None  # started while recharging: unknown
    assert t.describe(no_figure, settings) == "battery charging (13.85 V/battery)"
    assert _seen(t, status(capacity=None)) == 100  # float voltage
    assert _seen(t, status(on_battery=True, battery_v=72.4, capacity=None)) == 50  # 12.06 V/battery
    assert _seen(t, no_figure) == 50  # what was left at the end of the outage
    assert _seen(t, status(capacity=None)) == 100


def test_load_dip_at_the_switch_to_battery_is_ignored() -> None:
    """The UPS read 0 % for a moment after a 5-8 % load: the load shown stays ~6 %."""
    from upsguard.battery import BatteryTracker, runtime_minutes
    from upsguard.config import BatterySettings

    from .helpers import status

    tracker = BatteryTracker()
    for i, load in enumerate([5, 8, 6, 7, 5, 6, 8, 6] * 5):
        tracker.observe(status(i * 5, load=load))
    dip = status(200, on_battery=True, battery_v=78.7, load=0)
    tracker.observe(dip)
    assert tracker.load(dip) == 6
    no_figure = status(200, on_battery=True, battery_v=78.7, load=0, runtime=None)
    minutes = runtime_minutes(100, no_figure, BatterySettings(), tracker.load(no_figure))
    assert 120 <= minutes <= 240  # computed (no UPS figure): ~2-3 h, not 36 h
    higher = status(205, on_battery=True, battery_v=78.5, load=30)
    assert tracker.load(higher) == 30  # a real rise is shown at once
