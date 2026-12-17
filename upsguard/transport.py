"""HID transport for Voltronic/Megatec UPS boards behind a Cypress USB-serial bridge (0665:5161).

Same framing as the ``cypress`` subdriver of NUT ``nutdrv_qx``, but through the native Windows
HID driver (hidapi -> hid.dll), so no Zadig/libusb driver swap is needed:

* the command plus ``\\r`` is sent as output reports of 8 bytes (no report ID, so a 0x00 prefix);
* the reply arrives as 8-byte input reports on the interrupt endpoint, until ``\\r``.

Only commands in ``QUERY_COMMANDS`` can be sent. Action commands (shutdown, test, beeper,
enable/disable flags...) are refused here on purpose.
"""

from __future__ import annotations

import time
from dataclasses import dataclass

import hid

from . import protocol

VENDOR_ID = 0x0665
PRODUCT_ID = 0x5161
REPORT_SIZE = 8

# Read-only queries of the Megatec (Q1/F/I) and Voltronic (Q*) protocol families.
QUERY_COMMANDS = frozenset(
    {
        "QPI",  # protocol ID
        "QID",  # serial number
        "QVFW",  # firmware version
        "QMD",  # model, rated values
        "QRI",  # rated information
        "QGS",  # general status
        "QBV",  # battery voltage, capacity, runtime
        "QWS",  # warning status
        "QFS",  # last fault status
        "QFLAG",  # enabled/disabled settings (read only)
        "QMOD",  # operating mode (L line, B battery, F fault...)
        "Q1",  # Megatec status
        "F",  # Megatec rating info
        "I",  # Megatec UPS info
    }
)


class TransportError(Exception):
    """Communication with the UPS failed."""


@dataclass(frozen=True)
class Reply:
    command: str
    text: str | None  # the reply to this command, or None if none arrived in time
    others: list[str]  # lines read meanwhile that are not this command's reply
    elapsed_ms: float


def find_device_path() -> bytes | None:
    devices = hid.enumerate(VENDOR_ID, PRODUCT_ID)
    return devices[0]["path"] if devices else None


class UpsHid:
    def __init__(self, path: bytes | None = None) -> None:
        self._path = path
        self._dev: hid.device | None = None
        self._buffer = bytearray()

    def open(self) -> None:
        path = self._path or find_device_path()
        if path is None:
            raise TransportError(f"UPS {VENDOR_ID:04x}:{PRODUCT_ID:04x} not found")
        dev = hid.device()
        try:
            dev.open_path(path)
        except OSError as exc:
            raise TransportError(f"cannot open UPS: {exc}") from exc
        self._dev = dev

    def close(self) -> None:
        if self._dev is not None:
            self._dev.close()
            self._dev = None

    def __enter__(self) -> "UpsHid":
        self.open()
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def drain(self, quiet_ms: int = 300) -> list[str]:
        """Read until the link has been quiet for ``quiet_ms``; return the lines discarded."""
        lines = []
        while (line := self._read_line(quiet_ms)) is not None:
            lines.append(line)
        return lines

    def query(self, command: str, timeout_s: float = 3.0) -> Reply:
        """Send a read-only query and wait for the line whose format fits it."""
        if command not in QUERY_COMMANDS:
            raise ValueError(f"refusing to send {command!r}: not a known read-only query")
        dev = self._require_open()

        payload = (command + "\r").encode("ascii")
        start = time.perf_counter()
        for i in range(0, len(payload), REPORT_SIZE):
            chunk = payload[i : i + REPORT_SIZE].ljust(REPORT_SIZE, b"\x00")
            if dev.write(b"\x00" + chunk) < 0:
                raise TransportError(f"write failed: {dev.error()}")

        others: list[str] = []
        deadline = start + timeout_s
        while (left_ms := int((deadline - time.perf_counter()) * 1000)) > 0:
            line = self._read_line(left_ms)
            if line is None:
                break
            if protocol.matches(command, line):
                return Reply(command, line, others, (time.perf_counter() - start) * 1000)
            others.append(line)
        return Reply(command, None, others, (time.perf_counter() - start) * 1000)

    def _read_line(self, timeout_ms: int) -> str | None:
        """Next \\r-terminated line, or None if no complete line arrives within ``timeout_ms``."""
        dev = self._require_open()
        deadline = time.perf_counter() + timeout_ms / 1000
        while b"\r" not in self._buffer:
            left_ms = int((deadline - time.perf_counter()) * 1000)
            if left_ms <= 0:
                return None
            chunk = dev.read(REPORT_SIZE, min(left_ms, 200))
            if chunk:
                self._buffer.extend(chunk)
        line, _, rest = bytes(self._buffer).partition(b"\r")
        self._buffer = bytearray(rest.lstrip(b"\x00"))  # padding after \r
        return line.replace(b"\x00", b"").decode("ascii", errors="replace")

    def _require_open(self) -> hid.device:
        if self._dev is None:
            raise TransportError("device is not open")
        return self._dev
