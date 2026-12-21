"""Settings, read from a TOML file (see config.example.toml)."""

from __future__ import annotations

import datetime as dt
import json
import os
import re
import sys
from dataclasses import dataclass, field, fields, is_dataclass
from pathlib import Path
from typing import Any

if sys.version_info >= (3, 11):
    import tomllib
else:  # pragma: no cover
    import tomli as tomllib

# C:\ProgramData\UPSGuard: only SYSTEM and Administrators can change anything in it.
#   Data\     config.toml, upsguard.log, history-YYYY-MM.csv, status.json, shutdown_script.log
#   Scripts\  the program to run when the shutdown starts (the place the settings suggest)
PROGRAM_DATA = Path(os.environ.get("ProgramData", r"C:\ProgramData")) / "UPSGuard"
DATA_DIR = PROGRAM_DATA / "Data"
SCRIPTS_DIR = PROGRAM_DATA / "Scripts"
DEFAULT_CONFIG_PATH = DATA_DIR / "config.toml"


class ConfigError(ValueError):
    pass


@dataclass
class UpsSettings:
    poll_interval: float = 5.0  # seconds between polls
    comm_lost_after: float = 30.0  # seconds without a valid status before "communication lost"


@dataclass
class ShutdownSettings:
    on_battery_minutes: float = 2.0  # start the PC shutdown after this long on battery...
    min_battery_percent: int = 20  # ...or when the battery capacity drops to this...
    on_low_battery_flag: bool = True  # ...or when the UPS itself flags "battery low"
    nas_script: str = ""  # run when the PC shutdown starts (empty: none)
    nas_timeout: float = 60.0  # seconds the script may run before it is abandoned
    warning_seconds: int = 60  # Windows countdown before it shuts down (cancelled if AC returns)
    enabled: bool = False  # False: only log and notify what would be done


@dataclass
class BatterySettings:
    # The UPS reports how many 12 V batteries it has, but not their size. Defaults: TS Shara
    # UPS Senno VT 3000 online (6 x 12 V 9 Ah, 3000 VA x 0.9 = 2700 W).
    capacity_ah: float = 9.0
    rated_watts: float = 2700.0


@dataclass
class AlertSettings:
    confirm_seconds: float = 5.0  # a condition must last this long before it is reported
    overload_percent: int = 90
    overtemp_celsius: float = 55.0


@dataclass
class TelegramSettings:
    bot_token: str = ""
    chat_id: str = ""
    prefix: str = "UPS"
    heartbeat_time: str = "09:00"  # daily "monitor active" message; empty disables it
    timeout: float = 15.0
    retries: int = 12
    retry_delay: float = 5.0

    @property
    def enabled(self) -> bool:
        return bool(self.bot_token and self.chat_id)

    @property
    def heartbeat(self) -> dt.time | None:
        if not self.heartbeat_time:
            return None
        try:
            return dt.time.fromisoformat(self.heartbeat_time)
        except ValueError as exc:
            raise ConfigError(f"telegram.heartbeat_time: {exc}") from exc


@dataclass
class DesktopSettings:
    enabled: bool = True
    timeout: int = 0  # seconds before the pop-up closes by itself (0: stays until OK)


@dataclass
class LogSettings:
    data_dir: str = str(DATA_DIR)  # log, history CSV and status.json
    history_interval: float = 60.0  # seconds between history rows (events are always recorded)


@dataclass
class Config:
    ups: UpsSettings = field(default_factory=UpsSettings)
    shutdown: ShutdownSettings = field(default_factory=ShutdownSettings)
    battery: BatterySettings = field(default_factory=BatterySettings)
    alerts: AlertSettings = field(default_factory=AlertSettings)
    telegram: TelegramSettings = field(default_factory=TelegramSettings)
    desktop: DesktopSettings = field(default_factory=DesktopSettings)
    log: LogSettings = field(default_factory=LogSettings)

    @property
    def data_dir(self) -> Path:
        return Path(self.log.data_dir)


def _fill(obj: Any, values: dict[str, Any], section: str) -> None:
    known = {f.name: f for f in fields(obj)}
    for key, value in values.items():
        name = f"{section}.{key}" if section else key
        if key not in known:
            raise ConfigError(f"unknown setting: {name}")
        current = getattr(obj, key)
        if is_dataclass(current):
            if not isinstance(value, dict):
                raise ConfigError(f"{name} must be a table")
            _fill(current, value, name)
            continue
        expected = type(current)
        if expected is float and isinstance(value, int) and not isinstance(value, bool):
            value = float(value)
        if not isinstance(value, expected) or (expected is int and isinstance(value, bool)):
            raise ConfigError(f"{name} must be {expected.__name__}, got {value!r}")
        setattr(obj, key, value)


def validate(cfg: Config) -> None:
    if cfg.ups.poll_interval < 1:
        raise ConfigError("ups.poll_interval must be at least 1 second")
    if cfg.ups.comm_lost_after < 2 * cfg.ups.poll_interval:
        raise ConfigError("ups.comm_lost_after must be at least twice ups.poll_interval")
    if cfg.shutdown.on_battery_minutes <= 0:
        raise ConfigError("shutdown.on_battery_minutes must be positive")
    if cfg.battery.capacity_ah <= 0 or cfg.battery.rated_watts <= 0:
        raise ConfigError("battery.capacity_ah and battery.rated_watts must be positive")
    if not 0 <= cfg.shutdown.warning_seconds <= 600:
        raise ConfigError("shutdown.warning_seconds must be between 0 and 600")
    if cfg.shutdown.nas_timeout <= 0:
        raise ConfigError("shutdown.nas_timeout must be positive")
    if not 0 <= cfg.shutdown.min_battery_percent <= 100:
        raise ConfigError("shutdown.min_battery_percent must be between 0 and 100")
    cfg.telegram.heartbeat  # noqa: B018 - raises on a bad time
    chat = cfg.telegram.chat_id
    if chat and not re.fullmatch(r"-?\d+|@\w+", chat):
        raise ConfigError(
            f"telegram.chat_id must be the numeric chat id (e.g. 123456789, or -100... for a group), "
            f"not {chat!r}: send /start to the bot, then read the id from its getUpdates"
        )


def load(path: Path | None = None) -> Config:
    """Read ``path`` (default: the ProgramData config). A missing default file means all defaults."""
    cfg = Config()
    target = path or DEFAULT_CONFIG_PATH
    if target.exists():
        try:
            data = tomllib.loads(target.read_text(encoding="utf-8"))
        except tomllib.TOMLDecodeError as exc:
            raise ConfigError(f"{target}: {exc}") from exc
        _fill(cfg, data, "")
    elif path is not None:
        raise ConfigError(f"config file not found: {target}")
    validate(cfg)
    return cfg


# -- writing -------------------------------------------------------------------------------

_HEADER = """\
# UPSGuard configuration, written by the UPSGuard settings window.
# Edit it as an administrator and run "upsguard service reload", or use the window.
# Every option is explained in config.example.toml.
"""


def _toml_value(value: Any) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return repr(value)
    text = str(value)
    if "'" not in text and "\n" not in text:
        return f"'{text}'"  # literal string: Windows paths need no escaping
    return json.dumps(text, ensure_ascii=False)  # a JSON string is a valid TOML basic string


_SAVED_BY = "# Last saved by "
_SAVED_BY_RE = re.compile(r"^# Last saved by (.+) on (\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})$", re.M)


def windows_user() -> str:
    """DOMAIN\\user of this process (the account that accepted the administrator prompt)."""
    try:
        import win32api

        return win32api.GetUserNameEx(2)  # NameSamCompatible: DOMAIN\user
    except Exception:  # noqa: BLE001 - not on Windows, or no pywin32
        user = os.environ.get("USERNAME", "")
        domain = os.environ.get("USERDOMAIN", "")
        return f"{domain}\\{user}" if domain and user else user


def saved_by(path: Path, now: dt.datetime | None = None, within: float = 120.0) -> str:
    """Who the settings window says saved ``path``, if that was in the last ``within`` seconds.
    Older (or no) record: "" (the file may have been edited by hand since)."""
    try:
        match = _SAVED_BY_RE.search(path.read_text(encoding="utf-8")[:2000])
    except OSError:
        return ""
    if not match:
        return ""
    when = dt.datetime.strptime(match.group(2), "%Y-%m-%d %H:%M:%S")
    age = ((now or dt.datetime.now()) - when).total_seconds()
    return match.group(1) if -60 <= age <= within else ""


def dumps(cfg: Config, saved_by: str = "") -> str:
    lines = [_HEADER]
    if saved_by:
        lines.insert(0, f"{_SAVED_BY}{saved_by} on {dt.datetime.now():%Y-%m-%d %H:%M:%S}")
    for section in fields(cfg):
        lines.append(f"\n[{section.name}]")
        for item in fields(getattr(cfg, section.name)):
            lines.append(f"{item.name} = {_toml_value(getattr(getattr(cfg, section.name), item.name))}")
    return "\n".join(lines) + "\n"


def save(cfg: Config, path: Path = DEFAULT_CONFIG_PATH, saved_by: str = "") -> None:
    """Validate, write to a temporary file, read it back, then replace ``path`` in one step
    (a power cut mid-write never leaves a half-written config)."""
    validate(cfg)
    tmp = path.with_name(path.name + ".new")
    tmp.write_text(dumps(cfg, saved_by), encoding="utf-8")
    try:
        if load(tmp) != cfg:
            raise ConfigError("the written configuration does not read back the same")
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)
