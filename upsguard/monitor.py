"""The polling loop: read the UPS, run the engine, dispatch the events."""

from __future__ import annotations

import datetime as dt
import logging
import threading
import time

from .config import Config
from .engine import Engine, Event, Kind
from .notify import DesktopNotifier, TelegramNotifier
from .recorder import Recorder
from .status import CommError, ParseError, UpsStatus, read_status
from .transport import TransportError, UpsHid

log = logging.getLogger(__name__)


class ShutdownActions:
    """Stage 2: dry run only. Stage 3 adds running the NAS script and shutting Windows down."""

    def __init__(self, cfg: Config) -> None:
        self.cfg = cfg
        if cfg.shutdown.enabled:
            log.error("shutdown.enabled = true, but real shutdown actions are not implemented yet: dry run")

    @property
    def dry_run(self) -> bool:
        return True

    def run(self, event: Event) -> None:
        script = self.cfg.shutdown.nas_script
        if script:
            log.warning("DRY RUN: would run %s", script)
        log.warning("DRY RUN: would shut the PC down (%s)", event.reason)


class Monitor:
    def __init__(self, cfg: Config, ups: UpsHid | None = None) -> None:
        self.cfg = cfg
        self.ups = ups or UpsHid()
        self.engine = Engine(cfg)
        self.telegram = TelegramNotifier(cfg.telegram)
        self.desktop = DesktopNotifier(cfg.desktop)
        self.recorder = Recorder(cfg.data_dir, cfg.log.history_interval)
        self.actions = ShutdownActions(cfg)
        self._open = False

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
            if event.kind is Kind.SHUTDOWN and self.actions.dry_run:
                message += " [dry run]"
            level = logging.WARNING if event.urgent else logging.INFO
            log.log(level, "%s: %s", event.kind.value, message)
            self.telegram.notify(message)
            if event.urgent:
                self.desktop.notify(message)
            if event.kind is Kind.SHUTDOWN:
                self.actions.run(event)

    def run(self, stop: threading.Event) -> None:
        interval = self.cfg.ups.poll_interval
        log.info(
            "UPSGuard starting: poll every %ss, shutdown after %s min on battery or at %s%%",
            interval, self.cfg.shutdown.on_battery_minutes, self.cfg.shutdown.min_battery_percent,
        )  # fmt: skip
        if not self.cfg.telegram.enabled:
            log.warning("Telegram not configured: no messages will be sent")
        self.telegram.start()
        try:
            status = self.poll()
            now = dt.datetime.now()
            events = self.engine.start(now, status)
            self.dispatch(events)
            self.recorder.record(now, self.engine.state, status, events)
            next_at = time.monotonic() + interval
            while not stop.wait(max(0.0, next_at - time.monotonic())):
                next_at += interval
                status = self.poll()
                now = dt.datetime.now()
                events = self.engine.update(now, status)
                self.dispatch(events)
                self.recorder.record(now, self.engine.state, status, events)
                if time.monotonic() > next_at:  # a slow poll: don't try to catch up
                    next_at = time.monotonic()
        finally:
            self.dispatch(self.engine.stop(dt.datetime.now()))
            self._close()
            self.telegram.close()
            log.info("UPSGuard stopped")

    def _close(self) -> None:
        if self._open:
            self.ups.close()
            self._open = False
