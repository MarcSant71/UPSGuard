"""Stage 1: protocol discovery. Sends READ-ONLY queries to the UPS and records the replies.

Usage (from the project root):
    .venv\\Scripts\\python tools\\probe.py [--attempts N] [--timeout S] [COMMAND ...]

It can run while ViewPower is active, but both programs then share the same USB link: every
program sees every reply, and the firmware may answer late. So each reply is paired with its
query by format, and the other lines read meanwhile are listed as "other".
"""

from __future__ import annotations

import argparse
import datetime as dt
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from upsguard.protocol import NAK, classify  # noqa: E402
from upsguard.transport import QUERY_COMMANDS, TransportError, UpsHid  # noqa: E402

DEFAULT_ORDER = ["QPI", "QID", "QVFW", "QMD", "QRI", "QGS", "QBV", "QWS", "QFS", "QFLAG", "Q1", "F", "I"]

Q1_BITS = [
    "utility fail",
    "battery low",
    "bypass/boost active",
    "UPS failed",
    "UPS is standby (offline)",
    "test in progress",
    "shutdown active",
    "beeper on",
]


def describe_q1(text: str) -> str | None:
    """Q1 reply: (MMM.M NNN.N PPP.P QQQ RR.R S.SS TT.T b7b6b5b4b3b2b1b0"""
    fields = text.lstrip("(").split()
    if len(fields) != 8 or len(fields[7]) != 8:
        return None
    names = ["input V", "input fault V", "output V", "load %", "freq Hz", "battery V", "temp C"]
    parts = [f"{n}={v}" for n, v in zip(names, fields)]
    active = [label for label, bit in zip(Q1_BITS, fields[7]) if bit == "1"]
    parts.append("flags: " + (", ".join(active) if active else "none"))
    return "; ".join(parts)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("commands", nargs="*", help="queries to send (default: all known ones)")
    parser.add_argument("--attempts", type=int, default=3, help="tries per query until a matching reply (default 3)")
    parser.add_argument("--timeout", type=float, default=3.0, help="seconds to wait for each reply")
    args = parser.parse_args()

    commands = [c.upper() for c in args.commands] or DEFAULT_ORDER
    unknown = [c for c in commands if c not in QUERY_COMMANDS]
    if unknown:
        parser.error(f"not read-only queries, refused: {', '.join(unknown)}")

    lines: list[str] = []

    def out(line: str = "") -> None:
        print(line)
        lines.append(line)

    out(f"UPSGuard probe - {dt.datetime.now().isoformat(timespec='seconds')}")
    def show_others(lines: list[str]) -> None:
        for line in lines:
            label = "/".join(classify(line)) or ("NAK" if line == NAK else "?")
            out(f"         other [{label}] {line!r}")

    summary: dict[str, str | None] = {}
    try:
        with UpsHid() as ups:
            show_others(ups.drain())
            for cmd in commands:
                summary[cmd] = None
                for n in range(1, args.attempts + 1):
                    r = ups.query(cmd, args.timeout)
                    result = repr(r.text) if r.text is not None else "no matching reply"
                    out(f"{cmd:<6} #{n} [{r.elapsed_ms:5.0f} ms] {result}")
                    show_others(r.others)
                    show_others(ups.drain())  # late replies, before the next query
                    if r.text is not None:
                        summary[cmd] = r.text
                        if cmd == "Q1" and (decoded := describe_q1(r.text)):
                            out(f"         {decoded}")
                        break
            out()
            out("Summary")
            for cmd, text in summary.items():
                out(f"  {cmd:<6} {text if text is not None else '-- not answered --'}")
    except TransportError as exc:
        out(f"ERROR: {exc}")
        return 1
    finally:
        logs = ROOT / "logs"
        logs.mkdir(exist_ok=True)
        log = logs / f"probe_{dt.datetime.now():%Y%m%d_%H%M%S}.txt"
        log.write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(f"\nsaved to {log}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
