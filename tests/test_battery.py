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


def test_runtime_matches_the_rated_autonomy() -> None:
    # TS Shara rates 4 h 30 min - 5 h at 90 W; 90 W of 2700 W is 3.3 % load
    settings = BatterySettings()
    full = status(on_battery=True, load=3)  # 81 W
    assert 270 <= runtime_minutes(100, full, settings) <= 330
    heavy = status(on_battery=True, load=50)
    assert runtime_minutes(100, heavy, settings) < 30
    assert runtime_minutes(None, full, settings) is None


def test_tracker_through_an_outage() -> None:
    settings = BatterySettings()
    t = BatteryTracker()
    assert t.percent(status(battery_v=CHARGING_V)) is None  # started while recharging: unknown
    assert t.describe(status(battery_v=CHARGING_V), settings) == "battery charging (13.85 V/battery)"
    assert t.percent(status()) == 100
    assert t.describe(status(), settings).startswith("battery 100% (charged), ~")
    assert t.percent(status(on_battery=True, battery_v=72.4)) == 50  # 12.06 V/battery
    assert t.describe(status(battery_v=CHARGING_V), settings).startswith(
        "battery charging (~50% at the end of the outage), ~"
    )
    assert t.percent(status()) == 100
