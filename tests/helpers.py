from __future__ import annotations

import datetime as dt

from upsguard.status import UpsStatus, parse_qgs

T0 = dt.datetime(2026, 12, 17, 12, 0, 0)

# Battery bank voltages measured on the TS Shara unit (6 x 12 V) on 2026-12-17
FLOAT_V = 81.7  # on line, charged (charger float)
CHARGING_V = 83.1  # on line, recharging after the outage
DISCHARGE_V = 76.3  # on battery, 4 % load, full battery


def qgs(
    *,
    utility_fail: bool = False,
    battery_low: bool = False,
    fault: bool = False,
    load: int = 8,
    temp: float = 27.8,
    input_v: float = 112.4,
    battery_v: float = FLOAT_V,
) -> str:
    """A QGS reply shaped like the probed TS Shara unit, with the chosen flags."""
    bits = "10" + "".join("1" if b else "0" for b in (utility_fail, battery_low, False, fault)) + "000001"
    vin = "000.0" if utility_fail else f"{input_v:05.1f}"
    return f"({vin} 60.0 109.4 60.0 000.3 {load:03d} 187.9 187.9 {battery_v:05.1f} ---.- {temp:05.1f} {bits}"


def status(
    at: dt.datetime | float = 0,
    *,
    on_battery: bool = False,
    battery_v: float | None = None,
    capacity: int | None = 100,
    runtime: int | None = 296,
    battery_low: bool = False,
    fault: bool = False,
    load: int = 8,
    temp: float = 27.8,
    warnings: tuple[int, ...] = (),
    mode: str | None = None,
) -> UpsStatus:
    if not isinstance(at, dt.datetime):
        at = T0 + dt.timedelta(seconds=at)
    if battery_v is None:
        battery_v = DISCHARGE_V if on_battery else FLOAT_V
    reply = qgs(utility_fail=on_battery, battery_low=battery_low, fault=fault, load=load, temp=temp, battery_v=battery_v)
    return UpsStatus(
        timestamp=at,
        general=parse_qgs(reply),
        ups_capacity=capacity,
        ups_runtime_minutes=runtime,
        mode=mode or ("B" if on_battery else "L"),
        warnings=warnings,
    )


def at(seconds: float) -> dt.datetime:
    return T0 + dt.timedelta(seconds=seconds)
