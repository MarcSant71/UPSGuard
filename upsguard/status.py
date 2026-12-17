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

# Portuguese (Brazil) versions of the tables above.
WARNINGS_PT = {
    0: "Bateria desconectada",
    1: "Neutro não conectado",
    2: "Falha na instalação elétrica (site fault)",
    3: "Sequência de fases incorreta",
    4: "Sequência de fases incorreta no bypass",
    5: "Frequência de entrada instável no bypass",
    6: "Bateria sobrecarregada",
    7: "Bateria baixa",
    8: "Alarme de sobrecarga",
    9: "Alarme do ventilador",
    10: "EPO (desligamento de emergência) ativado",
    11: "Não foi possível ligar o nobreak",
    12: "Alarme de temperatura alta",
    13: "Alarme do carregador",
    14: "Desligamento automático remoto",
    15: "Fusível de entrada L1 com defeito",
    16: "Fusível de entrada L2 com defeito",
    17: "Fusível de entrada L3 com defeito",
    18: "PFC positivo anormal em L1",
    19: "PFC negativo anormal em L1",
    20: "PFC positivo anormal em L2",
    21: "PFC negativo anormal em L2",
    22: "PFC positivo anormal em L3",
    23: "PFC negativo anormal em L3",
    24: "Comunicação CAN-bus anormal",
    25: "Circuito de sinal síncrono anormal",
    26: "Circuito de pulso síncrono anormal",
}

FAULTS_PT = {
    "01": "Tensão do barramento fora do padrão",
    "02": "Tensão do barramento acima do máximo",
    "03": "Tensão do barramento abaixo do mínimo",
    "04": "Diferença de tensão do barramento fora da faixa",
    "05": "Tensão do barramento caindo rápido demais",
    "06": "Sobrecorrente no indutor de entrada do PFC",
    "11": "Tensão do inversor fora do padrão",
    "12": "Tensão do inversor acima do máximo",
    "13": "Tensão do inversor abaixo do mínimo",
    "14": "Inversor em curto-circuito",
    "15": "Inversor da fase L2 em curto-circuito",
    "16": "Inversor da fase L3 em curto-circuito",
    "17": "Inversor L1L2 em curto-circuito",
    "18": "Inversor L2L3 em curto-circuito",
    "19": "Inversor L3L1 em curto-circuito",
    "21": "SCR da bateria em curto-circuito",
    "22": "SCR da rede em curto-circuito",
    "23": "Relé do inversor aberto",
    "24": "Relé do inversor em curto-circuito",
    "25": "Fios de entrada e saída invertidos",
    "26": "Bateria ligada com polaridade invertida",
    "27": "Tensão da bateria alta demais",
    "28": "Tensão da bateria baixa demais",
    "29": "Fusível da bateria aberto",
    "31": "Falha de comunicação CAN-bus",
    "32": "Falha no circuito de sinal do host",
    "33": "Falha no circuito de sinal síncrono",
    "34": "Falha no circuito de pulso síncrono",
    "35": "Cabo paralelo desconectado",
    "36": "Carga desbalanceada",
    "41": "Falha por temperatura alta",
    "42": "Falha de comunicação entre CPUs da placa de controle",
    "43": "Falha por sobrecarga",
    "44": "Falha no ventilador",
    "45": "Falha no carregador",
    "46": "Falha de modelo",
    "47": "Falha de comunicação da MCU",
}

MODES_PT = {
    "P": "ligando",
    "S": "standby",
    "Y": "bypass",
    "L": "rede",
    "B": "bateria",
    "T": "teste de bateria",
    "F": "falha",
    "E": "ECO",
    "C": "conversor",
    "D": "desligando",
    "H": "alta eficiência",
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


def parse_battery_count(reply: str) -> int | None:
    """QBV: batteries in series = count x groups (06 x 01 on the probed unit)."""
    f = _fields(reply, 5, "QBV")
    count, groups = _int(f[1]), _int(f[2])
    return count * max(groups or 1, 1) if count else None


# Resting voltage of one 12 V lead-acid (VRLA) battery -> state of charge (%).
# The UPS's own capacity figure jumps around (99 -> 71 % in 45 s at 4 % load while only
# ~0.2 % of the charge was used), so UPSGuard estimates it from the voltage instead.
# Under load the voltage sags, so the estimate errs low (on the safe side) at high load.
SOC_TABLE = [
    (10.50, 0),
    (11.31, 10),
    (11.58, 20),
    (11.75, 30),
    (11.90, 40),
    (12.06, 50),
    (12.20, 60),
    (12.32, 70),
    (12.42, 80),
    (12.50, 90),
    (12.70, 100),
]
# On line the charger holds ~13.6 V per battery (float); clearly above that it is still charging.
CHARGING_ABOVE = 13.66


def estimate_charge(volts_per_battery: float) -> int:
    """Interpolate SOC_TABLE."""
    if volts_per_battery <= SOC_TABLE[0][0]:
        return 0
    for (v0, p0), (v1, p1) in zip(SOC_TABLE, SOC_TABLE[1:]):
        if volts_per_battery <= v1:
            return round(p0 + (p1 - p0) * (volts_per_battery - v0) / (v1 - v0))
    return 100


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
    if _pt():
        return f"{FAULTS_PT.get(code, 'Falha desconhecida')} (código {code})"
    return f"{FAULTS.get(code, 'Unknown fault')} (code {code})"


def _pt() -> bool:
    from .i18n import current

    return current() == "pt"


def warning_text(index: int) -> str:
    if _pt():
        return WARNINGS_PT.get(index, f"Aviso bit {index}")
    return WARNINGS.get(index, f"Warning bit {index}")


def mode_text(mode: str | None) -> str:
    table = MODES_PT if _pt() else MODES
    return table.get(mode or "", mode or "?")


@dataclass(frozen=True)
class UpsStatus:
    """One poll of the UPS."""

    timestamp: dt.datetime
    general: GeneralStatus
    ups_capacity: int | None = None
    ups_runtime_minutes: int | None = None
    mode: str | None = None
    warnings: tuple[int, ...] = ()
    fault: str | None = None
    errors: tuple[str, ...] = field(default=())  # optional queries that failed this poll
    battery_count: int = 6  # 12 V batteries in series (from QBV)

    @property
    def on_battery(self) -> bool:
        return self.general.utility_fail or self.mode in ("B", "T")

    @property
    def volts_per_battery(self) -> float | None:
        v = self.general.battery_voltage
        return v / self.battery_count if v and self.battery_count else None

    @property
    def battery_percent(self) -> int | None:
        """Estimated charge, only while on battery: on line the charger voltage hides it."""
        vpb = self.volts_per_battery
        return estimate_charge(vpb) if self.on_battery and vpb is not None else None

    @property
    def battery_state(self) -> str:
        """'discharging', 'charging', 'charged' or 'unknown'."""
        if self.on_battery:
            return "discharging"
        vpb = self.volts_per_battery
        if vpb is None:
            return "unknown"
        return "charging" if vpb > CHARGING_ABOVE else "charged"

    @property
    def battery_low(self) -> bool:
        return self.general.battery_low or WARNING_LOW_BATTERY in self.warnings

    def to_dict(self) -> dict[str, object]:
        g = self.general
        return {
            "timestamp": self.timestamp.isoformat(timespec="seconds"),
            "on_battery": self.on_battery,
            "utility_fail": g.utility_fail,  # QGS bit; on_battery also follows QMOD
            "battery_low": self.battery_low,
            "mode": mode_text(self.mode) if self.mode else None,
            "input_voltage": g.input_voltage,
            "input_frequency": g.input_frequency,
            "output_voltage": g.output_voltage,
            "output_frequency": g.output_frequency,
            "output_current": g.output_current,
            "load_percent": g.load_percent,
            "battery_voltage": g.battery_voltage,
            "battery_state": self.battery_state,
            "battery_percent": self.battery_percent,  # UPSGuard's estimate (on battery only)
            "ups_capacity": self.ups_capacity,  # what the UPS reports (unreliable)
            "ups_runtime_minutes": self.ups_runtime_minutes,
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

    qbv = ask("QBV")
    capacity = runtime = None
    battery_count = 6
    if qbv is None:
        errors.append("no reply to QBV")
    else:
        try:
            capacity, runtime = parse_qbv(qbv)
            battery_count = parse_battery_count(qbv) or battery_count
        except ParseError as exc:
            errors.append(str(exc))
    warnings = optional("QWS", parse_qws) or ()
    mode = optional("QMOD", parse_qmod)
    fault = optional("QFS", parse_qfs) if general.ups_fault else None

    return UpsStatus(
        timestamp=now or dt.datetime.now(),
        general=general,
        ups_capacity=capacity,
        ups_runtime_minutes=runtime,
        mode=mode,
        warnings=warnings,
        fault=fault,
        errors=tuple(errors),
        battery_count=battery_count,
    )
