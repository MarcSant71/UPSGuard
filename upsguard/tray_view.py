"""What the tray icon shows: colour, tooltip and status text, from the service's status.json.

Kept apart from the Windows code (``tray``) so it can be tested.
"""

from __future__ import annotations

import datetime as dt
import json
from dataclasses import dataclass
from pathlib import Path

from . import __version__
from .config import DATA_DIR
from .engine import runtime_text
from .i18n import tr

STATUS_PATH = DATA_DIR / "status.json"
STALE_AFTER = 30.0  # seconds: older status.json means the service is not updating it
TOOLTIP_MAX = 127  # Windows truncates longer tray tips


@dataclass(frozen=True)
class View:
    icon: str  # online / battery / alert / unknown (upsguard/assets/<icon>.ico)
    headline: str
    details: tuple[str, ...] = ()
    from_ups: bool = False  # the headline is the UPS's state (else it is about the service)

    @property
    def tooltip(self) -> str:
        prefix = "UPS: " if self.from_ups else "UPSGuard: "
        text = "\n".join((prefix + self.headline, *self.details))
        return text if len(text) <= TOOLTIP_MAX else text[: TOOLTIP_MAX - 1] + "…"


def read_status(path: Path = STATUS_PATH) -> dict | None:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def short_runtime(minutes: int) -> str:
    """38 -> '~38 min', 129 -> '~2h09min'."""
    return "~" + runtime_text(minutes)


def battery_line(doc: dict) -> str:
    """E.g. 'Bateria: 100% (~38 min)' or 'Bateria: 85%, carregando (~30 min)'."""
    battery = doc.get("battery") or {}
    status = doc.get("status") or {}
    percent = battery.get("percent")
    charging = battery.get("charging", status.get("battery_state") == "charging")
    parts = []
    if percent is not None:
        parts.append(f"{percent}%")
    if charging:
        parts.append(tr("tray_charging"))
    text = ", ".join(parts)
    runtime = battery.get("runtime_minutes")
    if runtime:
        text = f"{text} ({short_runtime(runtime)})" if text else short_runtime(runtime)
    return tr("tray_battery_line", text=text) if text else ""


def make_view(doc: dict | None, now: dt.datetime, service_state: str | None) -> View:
    if service_state is None:
        return View("unknown", tr("tray_no_service"))
    if service_state in ("stopped", "stopping"):
        return View("unknown", tr("tray_service_stopped"))
    if doc is None:
        return View("unknown", tr("tray_starting" if service_state == "starting" else "tray_no_data"))
    try:
        age = (now - dt.datetime.fromisoformat(doc["updated"])).total_seconds()
    except (KeyError, TypeError, ValueError):
        return View("unknown", tr("tray_no_data"))
    if age > STALE_AFTER:
        return View("unknown", tr("tray_no_data"))

    state = doc.get("state")
    status = doc.get("status") or {}
    details = [line for line in (battery_line(doc),) if line]
    load = (doc.get("battery") or {}).get("load_percent", status.get("load_percent"))
    if load is not None:
        details.append(tr("tray_load", load=load))
    warnings = status.get("warnings") or []
    if status.get("fault"):
        warnings = [status["fault"], *warnings]
    if warnings:
        details.append(tr("tray_warnings", warnings=", ".join(warnings)))

    if state == "SHUTDOWN":
        return View("alert", tr("tray_shutdown"), tuple(details), from_ups=True)
    if state == "ON_BATTERY":
        return View("battery", tr("tray_on_battery"), tuple(details), from_ups=True)
    if state in ("COMM_LOST", "UNKNOWN"):
        return View("unknown", tr("tray_comm_lost"))
    return View("battery" if warnings else "online", tr("tray_online"), tuple(details), from_ups=True)


def status_text(view: View, doc: dict | None) -> str:
    """Longer text for the Status window."""
    lines = [view.headline, *view.details]
    status = (doc or {}).get("status") or {}

    def num(value: object, unit: str) -> str:
        return "-" if value is None else f"{value:.0f} {unit}" if isinstance(value, float) else f"{value} {unit}"

    if status:
        lines.append("")
        lines.append(f"{tr('status_input')}: {num(status.get('input_voltage'), 'V')}, "
                     f"{num(status.get('input_frequency'), 'Hz')}")  # fmt: skip
        lines.append(f"{tr('status_output')}: {num(status.get('output_voltage'), 'V')}, "
                     f"{num(status.get('output_frequency'), 'Hz')}")  # fmt: skip
        if status.get("battery_voltage") is not None:
            lines.append(f"{tr('status_bank')}: {status['battery_voltage']:.1f} V")
        lines.append(f"{tr('status_temp')}: {num(status.get('temperature'), '°C')}")
    lines.append("")
    if doc and doc.get("updated"):
        lines.append(tr("status_updated", time=str(doc["updated"]).split("T")[-1]))
    lines.append(tr("status_version", version=(doc or {}).get("version") or __version__))
    return "\n".join(lines)
