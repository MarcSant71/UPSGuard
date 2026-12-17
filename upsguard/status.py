"""Decoding of the Voltronic (PI01) replies into one ``UpsStatus`` snapshot.

Bit layouts and the warning/fault tables follow NUT's ``nutdrv_qx_voltronic.c``.
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, field
from typing import Protocol

# QWS: bit index -> warning (NUT voltronic_warning)
WARNINGS = {
    0: "Battery disconnected",
    1: "Neutral not connected",
    2: "Site fault",
    3: "Phase sequence incorrect",
    4: "Phase sequence incorrect in bypass",
    5: "Input frequency unstable in bypass",
    6: "Battery overcharged",
    7: "Low battery",
    8: "Overload alarm",
    9: "Fan alarm",
    10: "EPO enabled",
    11: "Unable to turn on UPS",
    12: "Over temperature alarm",
    13: "Charger alarm",
    14: "Remote auto shutdown",
    15: "L1 input fuse not working",
    16: "L2 input fuse not working",
    17: "L3 input fuse not working",
    18: "Positive PFC abnormal in L1",
    19: "Negative PFC abnormal in L1",
    20: "Positive PFC abnormal in L2",
    21: "Negative PFC abnormal in L2",
    22: "Positive PFC abnormal in L3",
    23: "Negative PFC abnormal in L3",
    24: "Abnormal in CAN-bus communication",
    25: "Abnormal in synchronous signal circuit",
    26: "Abnormal in synchronous pulse signal circuit",
}
WARNING_LOW_BATTERY = 7
WARNING_OVERLOAD = 8
WARNING_OVERTEMP = 12

# QFS: fault code -> description (NUT voltronic_fault, protocols other than 31)
FAULTS = {
    "01": "Bus voltage not within default setting",
    "02": "Bus voltage over maximum value",
    "03": "Bus voltage below minimum value",
    "04": "Bus voltage differences out of acceptable range",
    "05": "Bus voltage of slope rate drops too fast",
    "06": "Over current in PFC input inductor",
    "11": "Inverter voltage not within default setting",
    "12": "Inverter voltage over maximum value",
    "13": "Inverter voltage below minimum value",
    "14": "Inverter short-circuited",
    "15": "L2 phase inverter short-circuited",
    "16": "L3 phase inverter short-circuited",
    "17": "L1L2 inverter short-circuited",
    "18": "L2L3 inverter short-circuited",
    "19": "L3L1 inverter short-circuited",
    "21": "Battery SCR short-circuited",
    "22": "Line SCR short-circuited",
    "23": "Inverter relay open fault",
    "24": "Inverter relay short-circuited",
    "25": "Input and output wires oppositely connected",
    "26": "Battery oppositely connected",
    "27": "Battery voltage is too high",
    "28": "Battery voltage too low",
    "29": "Failure for battery fuse being open-circuited",
    "31": "CAN-bus communication fault",
    "32": "Host signal circuit fault",
    "33": "Synchronous signal circuit fault",
    "34": "Synchronous pulse signal circuit fault",
    "35": "Parallel cable disconnected",
    "36": "Load unbalanced",
    "41": "Over temperature fault",
    "42": "Communication failure between CPUs in control board",
    "43": "Overload fault",
    "44": "Fan failure",
    "45": "Charger failure",
    "46": "Model fault",
    "47": "MCU communication fault",
}

# QMOD: mode letter -> description
MODES = {
    "P": "power on",
    "S": "standby",
    "Y": "bypass",
    "L": "line",
    "B": "battery",
    "T": "battery test",
    "F": "fault",
    "E": "ECO",
    "C": "converter",
    "D": "shutting down",
    "H": "high efficiency",
}


class ParseError(ValueError):
    """A reply does not have the expected layout."""


def _num(token: str) -> float | None:
    """'---.-' and similar placeholders mean "not available"."""
    try:
        return float(token)
    except ValueError:
        return None


def _int(token: str) -> int | None:
    value = _num(token)
    return None if value is None else int(value)


def _fields(reply: str, count: int, command: str) -> list[str]:
    if not reply.startswith("("):
        raise ParseError(f"{command}: reply does not start with '(': {reply!r}")
    fields = reply[1:].split()
    if len(fields) != count:
        raise ParseError(f"{command}: expected {count} fields, got {len(fields)}: {reply!r}")
    return fields


@dataclass(frozen=True)
class GeneralStatus:
    """QGS: (input_V input_Hz output_V output_Hz output_A load% bus+ bus- batt+ batt- temp bits"""

    input_voltage: float | None
    input_frequency: float | None
    output_voltage: float | None
    output_frequency: float | None
    output_current: float | None
    load_percent: int | None
    battery_voltage: float | None
    temperature: float | None
    ups_type: str
    utility_fail: bool
    battery_low: bool
    bypass_active: bool
    ups_fault: bool
    test_in_progress: bool
    shutdown_active: bool


def parse_qgs(reply: str) -> GeneralStatus:
    f = _fields(reply, 12, "QGS")
    bits = f[11]
    if len(bits) != 12 or set(bits) - {"0", "1"}:
        raise ParseError(f"QGS: bad status bits {bits!r}")
    ups_type = {"00": "offline", "01": "line-interactive", "10": "online"}.get(bits[0:2], "unknown")
    return GeneralStatus(
        input_voltage=_num(f[0]),
        input_frequency=_num(f[1]),
        output_voltage=_num(f[2]),
        output_frequency=_num(f[3]),
        output_current=_num(f[4]),
        load_percent=_int(f[5]),
        battery_voltage=_num(f[8]),
        temperature=_num(f[10]),
        ups_type=ups_type,
        utility_fail=bits[2] == "1",
        battery_low=bits[3] == "1",
        bypass_active=bits[4] == "1",
        ups_fault=bits[5] == "1",
        test_in_progress=bits[7] == "1",
        shutdown_active=bits[8] == "1",
    )


def parse_qbv(reply: str) -> tuple[int | None, int | None]:
    """QBV: (voltage count groups capacity% runtime_min -> (capacity %, runtime minutes)"""
    f = _fields(reply, 5, "QBV")
    return _int(f[3]), _int(f[4])


def parse_qws(reply: str) -> tuple[int, ...]:
    """QWS: 64 bits -> indexes of the active warnings."""
    bits = reply[1:] if reply.startswith("(") else ""
    if len(bits) != 64 or set(bits) - {"0", "1"}:
        raise ParseError(f"QWS: bad reply {reply!r}")
    return tuple(i for i, b in enumerate(bits) if b == "1")


def parse_qmod(reply: str) -> str:
    if len(reply) != 2 or not reply.startswith("("):
        raise ParseError(f"QMOD: bad reply {reply!r}")
    return reply[1]


def parse_qfs(reply: str) -> str | None:
    """QFS -> fault description, or None for "(OK". Only meaningful when QGS flags a fault:
    without one, units answer with a stale or made-up record."""
    if reply == "(OK":
        return None
    code = reply[1:3]
    return f"{FAULTS.get(code, 'Unknown fault')} (code {code})"


def warning_text(index: int) -> str:
    return WARNINGS.get(index, f"Warning bit {index}")


@dataclass(frozen=True)
class UpsStatus:
    """One poll of the UPS."""

    timestamp: dt.datetime
    general: GeneralStatus
    battery_capacity: int | None = None
    runtime_minutes: int | None = None
    mode: str | None = None
    warnings: tuple[int, ...] = ()
    fault: str | None = None
    errors: tuple[str, ...] = field(default=())  # optional queries that failed this poll

    @property
    def on_battery(self) -> bool:
        return self.general.utility_fail or self.mode in ("B", "T")

    @property
    def battery_low(self) -> bool:
        return self.general.battery_low or WARNING_LOW_BATTERY in self.warnings

    def to_dict(self) -> dict[str, object]:
        g = self.general
        return {
            "timestamp": self.timestamp.isoformat(timespec="seconds"),
            "on_battery": self.on_battery,
            "battery_low": self.battery_low,
            "mode": MODES.get(self.mode or "", self.mode),
            "input_voltage": g.input_voltage,
            "input_frequency": g.input_frequency,
            "output_voltage": g.output_voltage,
            "output_frequency": g.output_frequency,
            "output_current": g.output_current,
            "load_percent": g.load_percent,
            "battery_voltage": g.battery_voltage,
            "battery_capacity": self.battery_capacity,
            "runtime_minutes": self.runtime_minutes,
            "temperature": g.temperature,
            "ups_type": g.ups_type,
            "bypass_active": g.bypass_active,
            "ups_fault": g.ups_fault,
            "test_in_progress": g.test_in_progress,
            "shutdown_active": g.shutdown_active,
            "warnings": [warning_text(i) for i in self.warnings],
            "fault": self.fault,
        }


class Queryable(Protocol):
    def query(self, command: str, timeout_s: float = ...) -> object: ...


class CommError(Exception):
    """The UPS did not give a usable status reply."""


def read_status(ups: Queryable, now: dt.datetime | None = None, attempts: int = 2) -> UpsStatus:
    """Poll QGS (required), then QBV, QWS and QMOD (best effort), and QFS if QGS flags a fault."""

    def ask(command: str) -> str | None:
        for _ in range(attempts):
            reply = ups.query(command).text  # type: ignore[attr-defined]
            if reply is not None:
                return reply
        return None

    qgs = ask("QGS")
    if qgs is None:
        raise CommError("no reply to QGS")
    general = parse_qgs(qgs)

    errors: list[str] = []

    def optional(command: str, parser):  # noqa: ANN001
        reply = ask(command)
        if reply is None:
            errors.append(f"no reply to {command}")
            return None
        try:
            return parser(reply)
        except ParseError as exc:
            errors.append(str(exc))
            return None

    capacity, runtime = optional("QBV", parse_qbv) or (None, None)
    warnings = optional("QWS", parse_qws) or ()
    mode = optional("QMOD", parse_qmod)
    fault = optional("QFS", parse_qfs) if general.ups_fault else None

    return UpsStatus(
        timestamp=now or dt.datetime.now(),
        general=general,
        battery_capacity=capacity,
        runtime_minutes=runtime,
        mode=mode,
        warnings=warnings,
        fault=fault,
        errors=tuple(errors),
    )
