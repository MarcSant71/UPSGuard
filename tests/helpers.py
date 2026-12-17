from __future__ import annotations

import datetime as dt

from upsguard.status import UpsStatus, parse_qgs

T0 = dt.datetime(2026, 12, 17, 12, 0, 0)


def qgs(
    *,
    utility_fail: bool = False,
    battery_low: bool = False,
    fault: bool = False,
    load: int = 8,
    temp: float = 27.8,
    input_v: float = 112.4,
) -> str:
    """A QGS reply shaped like the probed TS Shara unit, with the chosen flags."""
    bits = "10" + "".join("1" if b else "0" for b in (utility_fail, battery_low, False, fault)) + "000001"
    vin = "000.0" if utility_fail else f"{input_v:05.1f}"
    return f"({vin} 60.0 109.4 60.0 000.3 {load:03d} 187.9 187.9 081.7 ---.- {temp:05.1f} {bits}"


def status(
    at: dt.datetime | float = 0,
    *,
    on_battery: bool = False,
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
    return UpsStatus(
        timestamp=at,
        general=parse_qgs(qgs(utility_fail=on_battery, battery_low=battery_low, fault=fault, load=load, temp=temp)),
        battery_capacity=capacity,
        runtime_minutes=runtime,
        mode=mode or ("B" if on_battery else "L"),
        warnings=warnings,
    )


def at(seconds: float) -> dt.datetime:
    return T0 + dt.timedelta(seconds=seconds)
