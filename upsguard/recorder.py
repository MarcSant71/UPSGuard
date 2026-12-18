"""Log file, history CSV and status.json (read by the CLI and, later, the tray icon)."""

from __future__ import annotations

import csv
import datetime as dt
import json
import logging
import logging.handlers
import os
import sys
import time
from pathlib import Path

from . import __version__
from .engine import Event
from .status import UpsStatus

log = logging.getLogger(__name__)

REPLACE_TRIES = 10  # the tray (or an antivirus) may have status.json open for an instant
REPLACE_PAUSE = 0.05

HISTORY_FIELDS = [
    "timestamp", "state", "event", "on_battery", "utility_fail", "battery_low", "mode",
    "input_voltage", "input_frequency", "output_voltage", "output_frequency", "output_current",
    "load_percent", "battery_voltage", "battery_state", "est_battery_percent", "est_runtime_minutes",
    "ups_capacity", "ups_runtime_minutes", "temperature",
    "warnings", "fault",
]  # fmt: skip


def setup_logging(data_dir: Path | None, verbose: bool = False, console: bool = True) -> None:
    """Log to the console (unless ``console`` is false: a service has none) and to
    ``data_dir/upsguard.log``."""
    root = logging.getLogger()
    root.setLevel(logging.DEBUG if verbose else logging.INFO)
    fmt = logging.Formatter("%(asctime)s %(levelname)-7s %(name)s: %(message)s")
    if console and sys.stderr is not None:
        handler = logging.StreamHandler()
        handler.setFormatter(fmt)
        root.addHandler(handler)
    if data_dir is not None:
        data_dir.mkdir(parents=True, exist_ok=True)
        file = logging.handlers.RotatingFileHandler(
            data_dir / "upsguard.log", maxBytes=1_000_000, backupCount=5, encoding="utf-8"
        )
        file.setFormatter(fmt)
        root.addHandler(file)


class Recorder:
    def __init__(self, data_dir: Path, history_interval: float) -> None:
        self.data_dir = data_dir
        self.history_interval = history_interval
        self._last_row: dt.datetime | None = None
        data_dir.mkdir(parents=True, exist_ok=True)

    @property
    def status_path(self) -> Path:
        return self.data_dir / "status.json"

    def recent_loads(self, now: dt.datetime, minutes: float = 5) -> list[int]:
        """Loads recorded in the last ``minutes`` (oldest first), so a restarted service does
        not start without a load history. Reads only the end of the monthly file(s); any
        problem just means no history."""
        since = now - dt.timedelta(minutes=minutes)
        loads: list[tuple[dt.datetime, int]] = []
        for path in dict.fromkeys((self.history_path(since), self.history_path(now))):
            try:
                loads += _tail_loads(path, since, now)
            except (OSError, ValueError, csv.Error) as exc:
                log.debug("no recent loads from %s: %s", path, exc)
        return [load for _, load in sorted(loads)]

    def history_path(self, when: dt.datetime) -> Path:
        """Monthly file; a file written with other columns (older version) is left alone."""
        base = self.data_dir / f"history-{when:%Y-%m}"
        path, n = Path(f"{base}.csv"), 1
        while path.exists() and not self._same_columns(path):
            n += 1
            path = Path(f"{base}-{n}.csv")
        return path

    @staticmethod
    def _same_columns(path: Path) -> bool:
        with path.open(newline="", encoding="utf-8") as fh:
            return next(csv.reader(fh), None) == HISTORY_FIELDS

    def record(
        self,
        now: dt.datetime,
        state: str,
        status: UpsStatus | None,
        events: list[Event],
        battery: dict[str, object] | None = None,
    ) -> None:
        self.write_status(now, state, status, battery)
        due = self._last_row is None or (now - self._last_row).total_seconds() >= self.history_interval
        if events:
            for event in events:
                self._append(now, state, status, event.kind.value, battery)
        elif due:
            self._append(now, state, status, "", battery)
        else:
            return
        self._last_row = now

    def write_status(
        self, now: dt.datetime, state: str, status: UpsStatus | None, battery: dict[str, object] | None = None
    ) -> None:
        doc = {
            "updated": now.isoformat(timespec="seconds"),
            "version": __version__,  # of the running service: the tray may be newer or older
            "state": state,
            "battery": battery,  # UPSGuard's estimate (percent, runtime_minutes, text)
            "status": status.to_dict() if status else None,
        }
        tmp = self.status_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(doc, indent=2, ensure_ascii=False), encoding="utf-8")
        for attempt in range(REPLACE_TRIES):
            try:
                os.replace(tmp, self.status_path)
                return
            except PermissionError:  # the file is open elsewhere right now
                if attempt == REPLACE_TRIES - 1:
                    raise
                time.sleep(REPLACE_PAUSE)

    def _append(
        self, now: dt.datetime, state: str, status: UpsStatus | None, event: str, battery: dict[str, object] | None
    ) -> None:
        path = self.history_path(now)
        new = not path.exists()
        row: dict[str, object] = {"timestamp": now.isoformat(timespec="seconds"), "state": state, "event": event}
        if status is not None:
            data = status.to_dict()
            data["warnings"] = "; ".join(data["warnings"])  # type: ignore[arg-type]
            row.update({k: v for k, v in data.items() if k in HISTORY_FIELDS and k != "timestamp"})
        if battery is not None:
            row["est_battery_percent"] = battery.get("percent")
            row["est_runtime_minutes"] = battery.get("runtime_minutes")
        with path.open("a", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=HISTORY_FIELDS)
            if new:
                writer.writeheader()
            writer.writerow(row)


TAIL_BYTES = 32_768  # ~150 rows: far more than 5 minutes at one row per minute


def _tail_loads(path: Path, since: dt.datetime, now: dt.datetime) -> list[tuple[dt.datetime, int]]:
    if not path.exists():
        return []
    with path.open("rb") as f:
        header = f.readline().decode("utf-8-sig")
        f.seek(0, os.SEEK_END)
        size = f.tell()
        start = max(len(header.encode("utf-8")), size - TAIL_BYTES)
        f.seek(start)
        tail = f.read().decode("utf-8", errors="replace")
    lines = tail.splitlines()
    if start > len(header.encode("utf-8")) and lines:
        lines = lines[1:]  # the first line was cut
    out = []
    for row in csv.DictReader([header.strip(), *lines]):
        try:
            when = dt.datetime.fromisoformat(row["timestamp"])
            load = int(row["load_percent"])
        except (KeyError, TypeError, ValueError):
            continue
        if since <= when <= now:
            out.append((when, load))
    return out
