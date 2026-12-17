"""Command line: python -m upsguard {run,status,test-notify}."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys
import threading
import time
from pathlib import Path

from . import __version__
from .battery import BatteryTracker, runtime_minutes
from .config import Config, ConfigError, load
from .monitor import Monitor
from .notify import DesktopNotifier, TelegramError, send_telegram
from .recorder import setup_logging
from .status import read_status
from .transport import TransportError, UpsHid


def _load_config(args: argparse.Namespace) -> Config:
    cfg = load(Path(args.config) if args.config else None)
    if getattr(args, "data_dir", None):
        cfg.log.data_dir = args.data_dir
    return cfg


def cmd_run(args: argparse.Namespace) -> int:
    cfg = _load_config(args)
    setup_logging(cfg.data_dir, args.verbose)
    stop = threading.Event()
    # The loop runs in a thread so Ctrl+C reaches the main thread and stops it cleanly
    # (the "monitor stopped" message still goes out).
    worker = threading.Thread(target=Monitor(cfg).run, args=(stop,), name="monitor")
    worker.start()
    try:
        while worker.is_alive():
            worker.join(0.5)
    except KeyboardInterrupt:
        print("stopping...", file=sys.stderr)
        stop.set()
        worker.join()
    return 0


def _fmt(value: object, unit: str = "", digits: int = 1) -> str:
    if value is None:
        return "-"
    if isinstance(value, float):
        return f"{value:.{digits}f}{unit}"
    return f"{value}{unit}"


def _render(doc: dict, source: str) -> str:
    s = doc.get("status")
    lines = [f"UPSGuard  {doc.get('updated', '')}  ({source})", f"State     {doc.get('state', '-')}"]
    if not s:
        lines.append("No data from the UPS.")
        return "\n".join(lines)
    lines += [
        f"Mode      {s['mode'] or '-'}{'  ON BATTERY' if s['on_battery'] else ''}",
        f"Input     {_fmt(s['input_voltage'], ' V')}  {_fmt(s['input_frequency'], ' Hz')}",
        f"Output    {_fmt(s['output_voltage'], ' V')}  {_fmt(s['output_frequency'], ' Hz')}"
        f"  {_fmt(s['output_current'], ' A')}",
        f"Load      {_fmt(s['load_percent'], ' %')}",
        f"Battery   {(doc.get('battery') or {}).get('text', '-').removeprefix('battery ')}"
        f"{'  LOW' if s['battery_low'] else ''}",
        f"          {_fmt(s['battery_voltage'], ' V')} bank; the UPS itself says {_fmt(s['ups_capacity'], ' %')}"
        f" and ~{_fmt(s['ups_runtime_minutes'], ' min')} (unreliable)",
        f"Temp      {_fmt(s['temperature'], ' °C')}",
        f"Warnings  {'; '.join(s['warnings']) or 'none'}",
    ]
    if s.get("fault"):
        lines.append(f"Fault     {s['fault']}")
    return "\n".join(lines)


def _service_status(cfg: Config) -> dict | None:
    """status.json written by a running monitor, if it is fresh."""
    path = cfg.data_dir / "status.json"
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
        age = (dt.datetime.now() - dt.datetime.fromisoformat(doc["updated"])).total_seconds()
    except (OSError, ValueError, KeyError):
        return None
    return doc if age <= 3 * cfg.ups.poll_interval else None


def cmd_status(args: argparse.Namespace) -> int:
    cfg = _load_config(args)
    ups: UpsHid | None = None
    tracker = BatteryTracker()
    try:
        while True:
            doc = None if args.direct else _service_status(cfg)
            if doc is not None:
                text = _render(doc, "from the running monitor")
            else:
                if ups is None:
                    ups = UpsHid()
                    ups.open()
                st = read_status(ups)
                state = "ON BATTERY" if st.on_battery else "AC OK"
                percent = tracker.percent(st)
                battery = {
                    "percent": percent,
                    "runtime_minutes": runtime_minutes(percent, st, cfg.battery),
                    "text": tracker.describe(st, cfg.battery),
                }
                doc = {
                    "updated": st.timestamp.isoformat(timespec="seconds"),
                    "state": state,
                    "battery": battery,
                    "status": st.to_dict(),
                }
                text = _render(doc, "read from the UPS")
            if args.watch:
                os.system("cls" if os.name == "nt" else "clear")
            print(text)
            if not args.watch:
                return 0
            time.sleep(cfg.ups.poll_interval)
    except KeyboardInterrupt:
        return 0
    except TransportError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    finally:
        if ups is not None:
            ups.close()


def cmd_test_notify(args: argparse.Namespace) -> int:
    cfg = _load_config(args)
    ok = True
    text = f"Test message from UPSGuard {__version__} ({dt.datetime.now():%Y-%m-%d %H:%M})"
    if cfg.telegram.enabled:
        try:
            prefix = cfg.telegram.prefix
            send_telegram(cfg.telegram, f"{prefix}: {text}" if prefix else text)
            print("telegram: sent")
        except TelegramError as exc:
            print(f"telegram: FAILED - {exc}")
            ok = False
    else:
        print("telegram: not configured (telegram.bot_token / telegram.chat_id)")
    if cfg.desktop.enabled:
        DesktopNotifier(cfg.desktop).notify(text, urgent=False)
        print("desktop: pop-up requested")
    return 0 if ok else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="upsguard", description="UPS monitor for Voltronic/Megatec units")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    def common(p: argparse.ArgumentParser) -> None:
        p.add_argument("--config", help="config file (default: C:\\ProgramData\\UPSGuard\\config.toml)")
        p.add_argument("--data-dir", help="override log.data_dir")

    p = sub.add_parser("run", help="monitor in the foreground (Ctrl+C stops)")
    common(p)
    p.add_argument("-v", "--verbose", action="store_true")
    p.set_defaults(func=cmd_run)

    p = sub.add_parser("status", help="show the UPS status")
    common(p)
    p.add_argument("--watch", action="store_true", help="refresh every poll interval")
    p.add_argument("--direct", action="store_true", help="always read the UPS, ignore a running monitor")
    p.set_defaults(func=cmd_status)

    p = sub.add_parser("test-notify", help="send a test Telegram message and desktop pop-up")
    common(p)
    p.set_defaults(func=cmd_test_notify)

    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except ConfigError as exc:
        print(f"config error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
