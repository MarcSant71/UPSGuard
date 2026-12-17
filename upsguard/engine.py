"""Monitoring logic: turns successive UPS readings into events. No I/O, so it is fully testable.

Feed it one reading per poll (``None`` when the UPS did not answer). Conditions must last
``alerts.confirm_seconds`` before they are reported, so short blips do not page anyone. The PC
shutdown is requested once, at the first of: time on battery, battery capacity, low-battery flag.
If communication is lost while on battery, the UPS is assumed to still be on battery and the
shutdown timer keeps running (as NUT's upsmon does).
"""

from __future__ import annotations

import datetime as dt
import enum
from dataclasses import dataclass

from .battery import BatteryTracker, runtime_minutes
from .config import Config
from .i18n import tr
from .status import (
    WARNING_LOW_BATTERY,
    WARNING_OVERLOAD,
    WARNING_OVERTEMP,
    UpsStatus,
    mode_text,
    warning_text,
)


class Kind(enum.Enum):
    STARTED = "started"
    STOPPED = "stopped"
    POWER_FAIL = "power_fail"
    POWER_RESTORED = "power_restored"
    SHUTDOWN = "shutdown"
    SHUTDOWN_CANCELLED = "shutdown_cancelled"
    ALARM = "alarm"
    ALARM_CLEARED = "alarm_cleared"
    COMM_LOST = "comm_lost"
    COMM_RESTORED = "comm_restored"
    HEARTBEAT = "heartbeat"


URGENT = {Kind.POWER_FAIL, Kind.POWER_RESTORED, Kind.SHUTDOWN, Kind.SHUTDOWN_CANCELLED, Kind.ALARM, Kind.COMM_LOST}


@dataclass(frozen=True)
class Popup:
    """The desktop pop-up: a short title and plain sentences (Telegram keeps the details)."""

    title: str
    text: str
    info: bool = False  # good news: information icon instead of the warning one


@dataclass(frozen=True)
class Event:
    kind: Kind
    timestamp: dt.datetime
    message: str
    reason: str = ""  # SHUTDOWN: why
    popup: Popup | None = None  # urgent events: what the desktop pop-up shows

    @property
    def urgent(self) -> bool:
        return self.kind in URGENT


def friendly_duration(seconds: float) -> str:
    """For people: 35 -> '35 s', 120 -> '2 min', 125 -> '2 min 5 s', 3900 -> '1 h 05 min'."""
    seconds = int(round(seconds))
    h, rest = divmod(seconds, 3600)
    m, s = divmod(rest, 60)
    if h:
        return tr("dur_h", h=h, m=m)
    if m:
        return tr("dur_min_s", m=m, s=s) if s else tr("dur_min", m=m)
    return tr("dur_s", s=s)


def runtime_text(minutes: int) -> str:
    """38 -> '38 min', 129 -> '2h09min'."""
    hours, mins = divmod(int(minutes), 60)
    return f"{hours}h{mins:02d}min" if hours else f"{mins} min"


def format_duration(seconds: float) -> str:
    seconds = int(round(seconds))
    h, rest = divmod(seconds, 3600)
    m, s = divmod(rest, 60)
    if h:
        return f"{h}h{m:02d}m"
    if m:
        return f"{m}m{s:02d}s"
    return f"{s}s"


def summary(status: UpsStatus | None, battery: str = "", load: float | None = None) -> str:
    """Readings for a message; ``battery`` is BatteryTracker.describe() (the UPS's own
    runtime figure is unreliable, so it is left out)."""
    if status is None:
        return tr("no_data")
    g = status.general
    parts = [battery] if battery else []
    if load is None:
        load = g.load_percent
    if load is not None:
        parts.append(tr("sum_load", load=round(load)))
    if g.input_voltage is not None:
        parts.append(tr("sum_input", volts=f"{g.input_voltage:.0f}"))
    if g.temperature is not None:
        parts.append(f"{g.temperature:.0f} °C")
    return ", ".join(parts) or tr("no_data")


class Debounced:
    """A boolean condition that changes its reported value only after lasting ``confirm`` seconds."""

    def __init__(self) -> None:
        self.active = False
        self.since: dt.datetime | None = None  # when the raw value last became True
        self._pending_since: dt.datetime | None = None

    def update(self, raw: bool, now: dt.datetime, confirm: float) -> bool | None:
        """Return True when it turns on, False when it turns off, None when nothing changed."""
        if raw and self.since is None:
            self.since = now
        if raw == self.active:
            self._pending_since = None
            if not raw:
                self.since = None
            return None
        if self._pending_since is None:
            self._pending_since = now
        if (now - self._pending_since).total_seconds() < confirm:
            return None
        self.active = raw
        self._pending_since = None
        if not raw:
            self.since = None
        return raw


class Engine:
    def __init__(self, cfg: Config) -> None:
        self.cfg = cfg
        self.last_status: UpsStatus | None = None
        self.last_ok: dt.datetime | None = None
        self.comm_lost = False
        self.battery = Debounced()
        self._battery_started: dt.datetime | None = None
        self.shutdown_requested = False
        self.alarms: dict[str, Debounced] = {}
        self._alarm_text: dict[str, str] = {}
        self._next_heartbeat: dt.datetime | None = None
        self.battery_tracker = BatteryTracker()

    def _summary(self, status: UpsStatus | None) -> str:
        battery = self.battery_tracker.describe(status, self.cfg.battery) if status is not None else ""
        return summary(status, battery, self.battery_tracker.load(status))

    # -- public API ----------------------------------------------------------------

    @property
    def state(self) -> str:
        if self.shutdown_requested:
            return "SHUTDOWN"
        if self.comm_lost:
            return "COMM_LOST"
        if self.battery.active:
            return "ON_BATTERY"
        if self.last_status is None:
            return "UNKNOWN"
        return "ONLINE"

    def start(self, now: dt.datetime, status: UpsStatus | None) -> list[Event]:
        self.last_ok = now  # grace period for the first replies
        self._schedule_heartbeat(now)
        events = [Event(Kind.STARTED, now, tr("ev_started", summary=self._summary(status)))]
        events += self.update(now, status)
        return events

    def battery_estimate(self) -> dict[str, object]:
        """For status.json and the CLI."""
        status = self.last_status
        if status is None:
            return {"percent": None, "runtime_minutes": None, "load_percent": None, "text": tr("no_data")}
        percent = self.battery_tracker.percent(status)
        load = self.battery_tracker.load(status)
        return {
            "percent": percent,
            "runtime_minutes": runtime_minutes(percent, status, self.cfg.battery, load),
            "load_percent": None if load is None else round(load),  # smoothed (BatteryTracker.load)
            "charging": self.battery_tracker.charging(status),
            "text": self.battery_tracker.describe(status, self.cfg.battery),
        }

    def stop(self, now: dt.datetime, reason: str = "") -> list[Event]:
        # Only the monitoring stops: the wording must not suggest that the UPS is turning off.
        text = tr("ev_stopped_reason", reason=reason) if reason else tr("ev_stopped")
        return [Event(Kind.STOPPED, now, text)]

    def update(self, now: dt.datetime, status: UpsStatus | None) -> list[Event]:
        events: list[Event] = []
        events += self._update_comm(now, status)
        if status is not None:
            self.last_status = status
            self.battery_tracker.observe(status)  # follow the charge and the load on every reading
        events += self._update_power(now, status)
        if status is not None:
            events += self._update_alarms(now, status)
        events += self._update_heartbeat(now)
        return events

    # -- pieces --------------------------------------------------------------------

    def _update_comm(self, now: dt.datetime, status: UpsStatus | None) -> list[Event]:
        if status is not None:
            self.last_ok = now
            if self.comm_lost:
                self.comm_lost = False
                return [Event(Kind.COMM_RESTORED, now, tr("ev_comm_restored", summary=self._summary(status)))]
            return []
        assert self.last_ok is not None, "start() must be called first"
        silent = (now - self.last_ok).total_seconds()
        if self.comm_lost or silent < self.cfg.ups.comm_lost_after:
            return []
        self.comm_lost = True
        msg = tr("ev_comm_lost", duration=format_duration(silent))
        text = tr("pop_comm_lost", duration=friendly_duration(silent))
        if self.battery.active:
            msg += tr("ev_comm_lost_on_battery")
            text += "\n\n" + tr("pop_comm_lost_on_battery")
        return [Event(Kind.COMM_LOST, now, msg, popup=Popup(tr("pop_comm_lost_title"), text))]

    def _update_power(self, now: dt.datetime, status: UpsStatus | None) -> list[Event]:
        events: list[Event] = []
        # Without a reading, keep the last known power state (assume still on battery).
        raw = status.on_battery if status is not None else self.battery.active
        change = self.battery.update(raw, now, self.cfg.alerts.confirm_seconds)
        if change is True:
            text = tr("pop_power_fail")
            runtime = self.battery_estimate()["runtime_minutes"]
            if runtime:
                text += "\n\n" + tr("pop_runtime", runtime=runtime_text(runtime))  # type: ignore[arg-type]
            popup = Popup(tr("pop_power_fail_title"), text)
            events.append(Event(Kind.POWER_FAIL, now, tr("ev_power_fail", summary=self._summary(status)), popup=popup))
        elif change is False:
            was = self._battery_started
            summary_text = self._summary(status)
            if was:
                seconds = (now - was).total_seconds()
                text = tr("ev_power_restored_after", duration=format_duration(seconds), summary=summary_text)
                popup_text = tr("pop_power_restored_after", duration=friendly_duration(seconds))
            else:
                text = tr("ev_power_restored", summary=summary_text)
                popup_text = tr("pop_power_restored")
            popup = Popup(tr("pop_power_restored_title"), popup_text, info=True)
            events.append(Event(Kind.POWER_RESTORED, now, text, popup=popup))
            if self.shutdown_requested:
                self.shutdown_requested = False
                popup = Popup(tr("pop_cancelled_title"), tr("pop_cancelled"), info=True)
                events.append(Event(Kind.SHUTDOWN_CANCELLED, now, tr("ev_shutdown_cancelled"), popup=popup))
        if self.battery.since is not None:
            self._battery_started = self.battery.since

        if raw and not self.shutdown_requested:
            found = self._shutdown_reason(now, status)
            if found:
                reason, why = found
                self.shutdown_requested = True
                text = why + "\n" + tr("pop_shutdown_in", seconds=self.cfg.shutdown.warning_seconds)
                message = tr("ev_shutdown", reason=reason, summary=self._summary(status))
                events.append(Event(Kind.SHUTDOWN, now, message, reason, Popup(tr("pop_shutdown_title"), text)))
        return events

    def _shutdown_reason(self, now: dt.datetime, status: UpsStatus | None) -> tuple[str, str] | None:
        """(reason for the message and the log, sentence for the pop-up), or None."""
        sd = self.cfg.shutdown
        since = self.battery.since
        if since is not None:
            elapsed = (now - since).total_seconds()
            if elapsed >= sd.on_battery_minutes * 60:
                return (
                    tr("reason_on_battery", duration=format_duration(elapsed)),
                    tr("pop_shutdown_on_battery", duration=friendly_duration(sd.on_battery_minutes * 60)),
                )
        if status is None:
            return None
        percent = self.battery_tracker.percent(status)  # the UPS's figure, as ViewPower uses it
        if percent is not None and percent <= sd.min_battery_percent:
            return tr("reason_battery_percent", percent=percent), tr("pop_shutdown_percent", percent=percent)
        if sd.on_low_battery_flag and status.battery_low:
            return tr("reason_battery_low"), tr("pop_shutdown_low")
        return None

    def _conditions(self, status: UpsStatus) -> dict[str, tuple[bool, str]]:
        g = status.general
        a = self.cfg.alerts
        load = g.load_percent
        temp = g.temperature
        conditions = {
            "fault": (
                g.ups_fault or status.mode == "F",
                tr("alarm_fault", fault=status.fault or tr("alarm_fault_unknown")),
            ),
            "overload": (
                (load is not None and load >= a.overload_percent) or WARNING_OVERLOAD in status.warnings,
                tr("alarm_overload", load=load),
            ),
            "overtemp": (
                (temp is not None and temp >= a.overtemp_celsius) or WARNING_OVERTEMP in status.warnings,
                tr("alarm_overtemp", temp=temp),
            ),
            "bypass": (status.mode == "Y", tr("alarm_bypass")),
        }
        skip = {WARNING_OVERLOAD, WARNING_OVERTEMP}
        if status.on_battery:
            skip.add(WARNING_LOW_BATTERY)  # handled by the shutdown logic
        for i in status.warnings:
            if i not in skip:
                conditions[f"warning:{i}"] = (True, tr("alarm_warning", text=warning_text(i)))
        for key in self.alarms:  # warnings that went away
            conditions.setdefault(key, (False, ""))
        return conditions

    def _update_alarms(self, now: dt.datetime, status: UpsStatus) -> list[Event]:
        events: list[Event] = []
        for key, (raw, text) in self._conditions(status).items():
            cond = self.alarms.setdefault(key, Debounced())
            change = cond.update(raw, now, self.cfg.alerts.confirm_seconds)
            if change is True:
                self._alarm_text[key] = text
                popup = Popup(tr("pop_alarm_title"), text + ".")
                events.append(Event(Kind.ALARM, now, tr("ev_alarm", text=text), popup=popup))
            elif change is False:
                events.append(Event(Kind.ALARM_CLEARED, now, tr("ev_alarm_cleared", text=self._alarm_text.pop(key, key))))
        return events

    def _schedule_heartbeat(self, now: dt.datetime) -> None:
        at = self.cfg.telegram.heartbeat
        if at is None:
            self._next_heartbeat = None
            return
        candidate = dt.datetime.combine(now.date(), at)
        if candidate <= now:
            candidate += dt.timedelta(days=1)
        self._next_heartbeat = candidate

    def _update_heartbeat(self, now: dt.datetime) -> list[Event]:
        if self._next_heartbeat is None or now < self._next_heartbeat:
            return []
        self._schedule_heartbeat(now)
        status = self.last_status
        mode = mode_text(status.mode) if status else "?"
        state = tr(f"state_{self.state.lower()}")
        active = [self._alarm_text[k] for k, c in self.alarms.items() if c.active and k in self._alarm_text]
        msg = tr("ev_heartbeat", state=state, mode=mode, summary=self._summary(status))
        if active:
            msg += tr("ev_heartbeat_alarms", alarms="; ".join(active))
        return [Event(Kind.HEARTBEAT, now, msg)]
