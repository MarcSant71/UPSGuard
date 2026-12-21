"""The polling loop: read the UPS, run the engine, dispatch the events."""

from __future__ import annotations

import datetime as dt
import logging
import threading
import time

from .actions import ShutdownActions
from .config import Config
from .engine import Engine, Event, Kind
from .i18n import tr
from .notify import DesktopNotifier, TelegramNotifier
from .recorder import Recorder
from .status import CommError, ParseError, UpsStatus, read_status
from .transport import TransportError, UpsHid

log = logging.getLogger(__name__)


SECRET_SETTINGS = {"telegram.bot_token"}


def changed_settings(old: Config, new: Config) -> list[str]:
    """'section.key old -> new' for each difference; secrets show only that they changed."""
    from dataclasses import fields

    out: list[str] = []
    for section in fields(old):
        a, b = getattr(old, section.name), getattr(new, section.name)
        for item in fields(a):
            before, after = getattr(a, item.name), getattr(b, item.name)
            if before != after:
                name = f"{section.name}.{item.name}"
                out.append(f"{name} changed" if name in SECRET_SETTINGS else f"{name} {before!r} -> {after!r}")
    return out


def _notes(notes: list[str]) -> str:
    """'. First note; second note' (a sentence starts with a capital letter), or ''."""
    if not notes:
        return ""
    text = "; ".join(notes)
    return ". " + text[0].upper() + text[1:]


class Monitor:
    def __init__(self, cfg: Config, ups: UpsHid | None = None, actions: ShutdownActions | None = None) -> None:
        self.cfg = cfg
        self.ups = ups or UpsHid()
        self.engine = Engine(cfg)
        self.telegram = TelegramNotifier(cfg.telegram)
        self.desktop = DesktopNotifier(cfg.desktop)
        self.recorder = Recorder(cfg.data_dir, cfg.log.history_interval)
        self.actions = actions or ShutdownActions(cfg)
        self.actions.on_script_problem = self._script_problem
        self._open = False
        self._pending: Config | None = None
        self._pending_by = ""
        self._lock = threading.Lock()
        # Set by whoever stops the monitor (the service on a Windows shutdown, for example).
        self.stop_reason = ""
        self._record_failing = False
        self.flush_timeout = 20.0  # seconds to send the last Telegram messages when stopping

    def request_reload(self, cfg: Config, saved_by: str = "") -> None:
        """Apply ``cfg`` before the next poll (thread safe). ``saved_by``: the Windows user who
        saved it in the settings window, for the log (several people may use the PC)."""
        with self._lock:
            self._pending = cfg
            self._pending_by = saved_by

    def _apply_pending(self, now: dt.datetime) -> None:
        with self._lock:
            cfg, self._pending = self._pending, None
            who, self._pending_by = self._pending_by, ""
        if cfg is None:
            return
        if cfg.data_dir != self.cfg.data_dir:
            log.warning("log.data_dir changed: takes effect after a restart")
            cfg.log.data_dir = self.cfg.log.data_dir
        changes = changed_settings(self.cfg, cfg)
        self.cfg = cfg
        self.engine.cfg = cfg
        self.engine._schedule_heartbeat(now)
        self.actions.cfg = cfg
        self.desktop.settings = cfg.desktop
        self.recorder.history_interval = cfg.log.history_interval
        self.telegram.settings = cfg.telegram
        self.telegram.start()  # no-op if already running or still not configured
        by = f" (saved by {who})" if who else ""
        log.info("configuration reloaded%s: %s", by, ", ".join(changes) or "no changes")
        self._log_settings()

    def _log_settings(self) -> None:
        sd = self.cfg.shutdown
        log.info(
            "poll every %ss; PC shutdown after %s min on battery or at %s%%%s; script: %s",
            self.cfg.ups.poll_interval, sd.on_battery_minutes, sd.min_battery_percent,
            "" if sd.enabled else " (DRY RUN)", sd.nas_script or "none",
        )  # fmt: skip
        if not self.cfg.telegram.enabled:
            log.warning("Telegram not configured: no messages will be sent")

    def poll(self) -> UpsStatus | None:
        try:
            if not self._open:
                self.ups.open()
                self._open = True
            return read_status(self.ups)
        except (TransportError, OSError) as exc:
            log.warning("UPS read failed: %s", exc)
            self._close()
        except (CommError, ParseError) as exc:
            log.warning("UPS read failed: %s", exc)
        return None

    def dispatch(self, events: list[Event]) -> None:
        for event in events:
            message = event.message
            if event.kind is Kind.SHUTDOWN:
                notes = self.actions.shutdown(event.reason)
                if self.actions.dry_run:
                    message += tr("dry_run")
                else:
                    sd = self.cfg.shutdown
                    notes.insert(0, tr("note_windows_in", seconds=sd.warning_seconds))
                    if self.actions.nas_script_started:
                        notes.insert(1, tr("note_script_started"))
                message += _notes(notes)
            elif event.kind is Kind.SHUTDOWN_CANCELLED:
                message += _notes(self.actions.cancel())
            level = logging.WARNING if event.urgent else logging.INFO
            log.log(level, "%s: %s", event.kind.value, message)
            self.telegram.notify(message)
            if event.popup is not None:
                text = event.popup.text
                if event.kind is Kind.SHUTDOWN and self.actions.dry_run:
                    text += "\n\n" + tr("pop_dry_run")
                self.desktop.notify(text, event.popup.title, event.popup.info)

    def _script_problem(self, problem: str) -> None:
        """Called from the script's thread when it failed: say so before Windows goes down."""
        self.telegram.notify(problem)
        self.desktop.notify(problem, tr("pop_script_failed_title"))

    def run(self, stop: threading.Event) -> None:
        log.info("UPSGuard starting")
        self._log_settings()
        self.telegram.start()
        self._seed_loads()
        try:
            status = self.poll()
            now = dt.datetime.now()
            events = self.engine.start(now, status)
            self.dispatch(events)
            self._record(now, status, events)
            next_at = time.monotonic() + self.cfg.ups.poll_interval
            while not stop.wait(max(0.0, next_at - time.monotonic())):
                self._apply_pending(dt.datetime.now())
                next_at += self.cfg.ups.poll_interval
                status = self.poll()
                now = dt.datetime.now()
                events = self.engine.update(now, status)
                self.dispatch(events)
                self._record(now, status, events)
                if time.monotonic() > next_at:  # a slow poll: don't try to catch up
                    next_at = time.monotonic()
        except Exception:
            self.stop_reason = tr("reason_error")
            raise
        finally:
            self.dispatch(self.engine.stop(dt.datetime.now(), self.stop_reason))
            self._close()
            self.telegram.close(self.flush_timeout)
            log.info("UPSGuard stopped")

    def _seed_loads(self) -> None:
        try:
            loads = self.recorder.recent_loads(dt.datetime.now())
        except Exception as exc:  # noqa: BLE001 - only an estimate: never stop the start
            log.warning("could not read the recent loads from the history: %s", exc)
            return
        if loads:
            self.engine.battery_tracker.seed(loads)
            log.info("load history: %d reading(s) from the last 5 minutes (%s %%)", len(loads), ", ".join(map(str, loads)))

    def _record(self, now: dt.datetime, status: object, events: list[Event]) -> None:
        """The log files and status.json are secondary: failing to write them must never stop
        the monitoring (and with it the PC shutdown)."""
        try:
            self.recorder.record(now, self.engine.state, status, events, self.engine.battery_estimate())  # type: ignore[arg-type]
        except OSError as exc:
            if not self._record_failing:
                log.warning("could not write the status or history files (monitoring continues): %s", exc)
            self._record_failing = True
        else:
            if self._record_failing:
                log.info("status and history files written again")
            self._record_failing = False

    def _close(self) -> None:
        if self._open:
            self.ups.close()
            self._open = False
