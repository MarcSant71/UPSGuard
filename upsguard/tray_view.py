"""What the tray icon shows: colour, tooltip and status text, from the service's status.json.

Kept apart from the Windows code (``tray``) so it can be tested.
"""

from __future__ import annotations

import datetime as dt
import json
from dataclasses import dataclass
from pathlib import Path

from .config import PROGRAM_DATA
from .engine import format_duration
from .i18n import tr

STATUS_PATH = PROGRAM_DATA / "status.json"
STALE_AFTER = 30.0  # seconds: older status.json means the service is not updating it
TOOLTIP_MAX = 127  # Windows truncates longer tray tips


@dataclass(frozen=True)
class View:
    icon: str  # online / battery / alert / unknown (upsguard/assets/<icon>.ico)
    headline: str
    details: tuple[str, ...] = ()

    @property
    def tooltip(self) -> str:
        text = "\n".join(("UPSGuard: " + self.headline, *self.details))
        return text if len(text) <= TOOLTIP_MAX else text[: TOOLTIP_MAX - 1] + "…"


def read_status(path: Path = STATUS_PATH) -> dict | None:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def battery_line(doc: dict) -> str:
    battery = doc.get("battery") or {}
    status = doc.get("status") or {}
    percent = battery.get("percent")
    state = status.get("battery_state")
    if state == "charged":
        text = tr("tray_charged")
    elif percent is None:
        text = tr("tray_charging") if state == "charging" else ""
    else:
        text = tr("tray_battery", percent=percent)
        if state == "charging":
            text += f" ({tr('tray_charging').lower()})"
    runtime = battery.get("runtime_minutes")
    if runtime:
        runtime_text = tr("tray_runtime", runtime=format_duration(runtime * 60))
        text = f"{text}, {runtime_text}" if text else runtime_text
    return text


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
    if status.get("load_percent") is not None:
        details.append(tr("tray_load", load=status["load_percent"]))
    warnings = status.get("warnings") or []
    if status.get("fault"):
        warnings = [status["fault"], *warnings]
    if warnings:
        details.append(tr("tray_warnings", warnings=", ".join(warnings)))

    if state == "SHUTDOWN":
        return View("alert", tr("tray_shutdown"), tuple(details))
    if state == "ON_BATTERY":
        return View("battery", tr("tray_on_battery"), tuple(details))
    if state in ("COMM_LOST", "UNKNOWN"):
        return View("unknown", tr("tray_comm_lost"))
    return View("battery" if warnings else "online", tr("tray_online"), tuple(details))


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
    if doc and doc.get("updated"):
        lines.append("")
        lines.append(tr("status_updated", time=str(doc["updated"]).split("T")[-1]))
    return "\n".join(lines)
