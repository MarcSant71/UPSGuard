"""Windows service: the monitor runs as SYSTEM from boot, before anyone logs in.

* The service process is the program itself, started by Windows as ``upsguard.exe service-host``.
* Config and data live in ``C:\\ProgramData\\UPSGuard``; only SYSTEM and Administrators may write
  there, and only they may read ``config.toml`` (it holds the Telegram token).
* ``sc control UPSGuard paramchange`` (``upsguard service reload``) re-reads the config without a
  restart; an invalid config is logged and the running one is kept.
* Windows' pre-shutdown notice stops the monitor with time to send the last messages
  ("Monitoring stopped: Windows is shutting down").
* The service refuses to be registered from a folder that ordinary users can change, and refuses
  to run a shutdown script they can change (see ``winsec``): either would hand them SYSTEM rights.
"""

from __future__ import annotations

import ctypes
import logging
import shutil
import sys
import threading
import time
from pathlib import Path

from .actions import SCRIPT_LOG, ShutdownActions
from .config import DATA_DIR, DEFAULT_CONFIG_PATH, PROGRAM_DATA, SCRIPTS_DIR, Config, ConfigError, load, saved_by
from .i18n import tr
from .monitor import Monitor
from .recorder import setup_logging

log = logging.getLogger(__name__)

SERVICE_NAME = "UPSGuard"
DISPLAY_NAME = "UPSGuard UPS monitor"
DESCRIPTION = (
    "Monitors the UPS over USB, sends alerts and shuts the PC down on a long power failure. "
    "The UPS itself is never turned off."
)
PRESHUTDOWN_MS = 30_000  # time Windows gives us to send the last messages when it shuts down
STARTER_CONFIG = """\
# UPSGuard configuration. Change it with the UPSGuard settings window, or edit it as an
# administrator and run "upsguard service reload". Every option is explained in
# https://github.com/MarcSant71/UPSGuard/blob/main/config.example.toml

[shutdown]
enabled = true
"""


class ServiceError(Exception):
    pass


def is_admin() -> bool:
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except (AttributeError, OSError):
        return False


# The console and windowed programs of each layout: the installed program (the official Python,
# renamed), or a development Python.
_PAIRS = {"upsguard": ("upsguard.exe", "upsguardw.exe"), "python": ("python.exe", "pythonw.exe")}


def _sibling(windowed: bool) -> Path:
    exe = Path(sys.executable)
    stem = exe.stem.lower().removesuffix("w")
    pair = _PAIRS.get(stem)
    if pair is None:
        return exe
    wanted = exe.with_name(pair[1] if windowed else pair[0])
    return wanted if wanted.exists() else exe


def program_command() -> list[str]:
    """How Windows should start this program: the frozen exe, or (upsguard|python).exe -m upsguard."""
    if getattr(sys, "frozen", False):
        return [sys.executable]
    return [str(_sibling(windowed=False)), "-m", "upsguard"]


def gui_command() -> list[str]:
    """How to start a window: the program without a console (upsguardw.exe or pythonw.exe)."""
    if getattr(sys, "frozen", False):
        windowed = Path(sys.executable).with_name("upsguardw.exe")
        return [str(windowed if windowed.exists() else sys.executable)]
    return [str(_sibling(windowed=True)), "-m", "upsguard"]


def load_service_config(path: Path = DEFAULT_CONFIG_PATH) -> Config:
    cfg = load(path)
    cfg.log.data_dir = str(DATA_DIR)  # the service always keeps its data in ProgramData\UPSGuard\Data
    return cfg


# -- the service itself -------------------------------------------------------------------

try:
    import servicemanager
    import win32service
    import win32serviceutil
except ImportError:  # not on Windows / pywin32 missing: only the pure helpers above work
    win32serviceutil = None  # type: ignore[assignment]

if win32serviceutil is not None:

    class UpsGuardService(win32serviceutil.ServiceFramework):
        _svc_name_ = SERVICE_NAME
        _svc_display_name_ = DISPLAY_NAME
        _svc_description_ = DESCRIPTION

        def __init__(self, args) -> None:  # noqa: ANN001
            super().__init__(args)
            self.stop_event = threading.Event()
            self.monitor: Monitor | None = None

        def GetAcceptedControls(self) -> int:  # noqa: N802 - pywin32 API
            return (
                super().GetAcceptedControls()
                | win32service.SERVICE_ACCEPT_PRESHUTDOWN
                | win32service.SERVICE_ACCEPT_PARAMCHANGE
            )

        def SvcDoRun(self) -> None:  # noqa: N802
            setup_logging(DATA_DIR, console=False)
            try:
                cfg = load_service_config()
            except (ConfigError, OSError) as exc:
                log.error("invalid configuration, running with the defaults: %s", exc)
                servicemanager.LogErrorMsg(f"UPSGuard: invalid configuration ({exc}); using the defaults")
                cfg = Config()
                cfg.log.data_dir = str(DATA_DIR)
            from .winsec import script_problem

            self.monitor = Monitor(cfg, actions=ShutdownActions(cfg, check_script=script_problem))
            try:
                self.monitor.run(self.stop_event)
            except Exception:  # noqa: BLE001 - logged, then Windows restarts the service
                log.exception("monitor crashed")
                servicemanager.LogErrorMsg("UPSGuard: the monitor crashed, see upsguard.log")
                raise

        def _stop(self, reason: str) -> None:
            if self.monitor is not None:
                self.monitor.stop_reason = reason
            self.ReportServiceStatus(win32service.SERVICE_STOP_PENDING, waitHint=PRESHUTDOWN_MS)
            self.stop_event.set()

        def SvcStop(self) -> None:  # noqa: N802
            self._stop(tr("reason_service_stopped"))

        def SvcShutdown(self) -> None:  # noqa: N802 - only if pre-shutdown was not delivered
            self._stop(tr("reason_windows_shutdown"))

        def SvcOtherEx(self, control: int, event_type: int, data: object) -> None:  # noqa: N802
            if control == win32service.SERVICE_CONTROL_PRESHUTDOWN:
                self._stop(tr("reason_windows_shutdown"))
            elif control == win32service.SERVICE_CONTROL_PARAMCHANGE:
                self._reload()

        def _reload(self) -> None:
            try:
                cfg = load_service_config()
            except (ConfigError, OSError) as exc:
                log.error("configuration NOT reloaded, keeping the current one: %s", exc)
                return
            if self.monitor is not None:
                self.monitor.request_reload(cfg, saved_by(DEFAULT_CONFIG_PATH))


def host() -> int:
    """Entry point when Windows starts the service (``upsguard service-host``)."""
    servicemanager.Initialize()
    servicemanager.PrepareToHostSingle(UpsGuardService)
    servicemanager.StartServiceCtrlDispatcher()
    return 0


# -- install / remove / control (administrators) ------------------------------------------


def _require_admin() -> None:
    if not is_admin():
        raise ServiceError("run this as an administrator")


# Files that 0.1.x kept directly in C:\ProgramData\UPSGuard; they now live in Data\.
OLD_DATA_FILES = ("config.toml", "config.toml.bak", "status.json", "upsguard.log*", "history-*.csv",
                  "nas_shutdown.log*")


def move_old_data(root: Path = PROGRAM_DATA, data: Path = DATA_DIR) -> list[str]:
    """Move the files of the old layout into Data (never over a newer file there)."""
    data.mkdir(parents=True, exist_ok=True)
    moved = []
    for pattern in OLD_DATA_FILES:
        for old in root.glob(pattern):
            new = data / old.name
            if old.is_file() and not new.exists():
                old.replace(new)
                moved.append(old.name)
    # The script's output log had a NAS-specific name up to 0.2.1.
    old_log, new_log = data / "nas_shutdown.log", data / SCRIPT_LOG
    if old_log.is_file() and not new_log.exists():
        old_log.replace(new_log)
        moved.append(f"{old_log.name} -> {new_log.name}")
    return moved


def prepare_data_dir(config_from: Path | None = None) -> Path:
    """Create C:\\ProgramData\\UPSGuard (Data\\ and Scripts\\) with safe permissions and a config file."""
    from .winsec import protect_data_dir, protect_secret_file

    protect_data_dir(PROGRAM_DATA)  # Data\ and Scripts\ inherit it
    move_old_data()
    SCRIPTS_DIR.mkdir(exist_ok=True)
    target = DEFAULT_CONFIG_PATH
    if config_from is not None:
        load(config_from)  # refuse an invalid file before replacing anything
        if target.exists():
            shutil.copy2(target, target.with_suffix(".toml.bak"))
        shutil.copyfile(config_from, target)
    elif not target.exists():
        target.write_text(STARTER_CONFIG, encoding="utf-8")
    protect_secret_file(target)
    for backup in DATA_DIR.glob("config.toml.bak"):
        protect_secret_file(backup)
    return target


def install(config_from: Path | None = None, start: bool = True) -> list[str]:
    """Register (or update) the service and start it. Returns what was done."""
    _require_admin()
    from .winsec import untrusted_writers

    command = program_command()
    exe = Path(command[0])
    writers = untrusted_writers(exe)
    if writers:
        raise ServiceError(
            f"{exe.parent} can be changed by non-administrators ({', '.join(writers)}); "
            "install UPSGuard under C:\\Program Files first"
        )
    done = [f"configuration: {prepare_data_dir(config_from)}"]
    bin_path = " ".join(f'"{part}"' if " " in part or part == command[0] else part for part in command)
    bin_path += " service-host"

    scm = win32service.OpenSCManager(None, None, win32service.SC_MANAGER_ALL_ACCESS)
    try:
        try:
            svc = win32service.OpenService(scm, SERVICE_NAME, win32service.SERVICE_ALL_ACCESS)
            _stop_and_wait(svc)
            win32service.ChangeServiceConfig(
                svc, win32service.SERVICE_WIN32_OWN_PROCESS, win32service.SERVICE_AUTO_START,
                win32service.SERVICE_ERROR_NORMAL, bin_path, None, 0, None, "LocalSystem", None, DISPLAY_NAME,
            )  # fmt: skip
            done.append(f"service updated: {bin_path}")
        except win32service.error:
            svc = win32service.CreateService(
                scm, SERVICE_NAME, DISPLAY_NAME, win32service.SERVICE_ALL_ACCESS,
                win32service.SERVICE_WIN32_OWN_PROCESS, win32service.SERVICE_AUTO_START,
                win32service.SERVICE_ERROR_NORMAL, bin_path, None, 0, None, None, None,
            )  # fmt: skip
            done.append(f"service installed: {bin_path}")
        try:
            win32service.ChangeServiceConfig2(svc, win32service.SERVICE_CONFIG_DESCRIPTION, DESCRIPTION)
            win32service.ChangeServiceConfig2(svc, win32service.SERVICE_CONFIG_PRESHUTDOWN_INFO, PRESHUTDOWN_MS)
            restart = (win32service.SC_ACTION_RESTART, 10_000)
            win32service.ChangeServiceConfig2(
                svc, win32service.SERVICE_CONFIG_FAILURE_ACTIONS,
                {"ResetPeriod": 86_400, "RebootMsg": None, "Command": None, "Actions": [restart] * 3},
            )  # fmt: skip
            # Also restart when the service stops with an error, not only when the process dies.
            win32service.ChangeServiceConfig2(svc, win32service.SERVICE_CONFIG_FAILURE_ACTIONS_FLAG, True)
            if start:
                win32service.StartService(svc, None)
                _wait_for(svc, win32service.SERVICE_RUNNING, 20)
                done.append("service started")
        finally:
            win32service.CloseServiceHandle(svc)
    finally:
        win32service.CloseServiceHandle(scm)
    return done


def remove() -> list[str]:
    _require_admin()
    scm = win32service.OpenSCManager(None, None, win32service.SC_MANAGER_ALL_ACCESS)
    try:
        try:
            svc = win32service.OpenService(scm, SERVICE_NAME, win32service.SERVICE_ALL_ACCESS)
        except win32service.error:
            return ["service was not installed"]
        try:
            _stop_and_wait(svc)
            win32service.DeleteService(svc)
        finally:
            win32service.CloseServiceHandle(svc)
    finally:
        win32service.CloseServiceHandle(scm)
    return [f"service removed (data kept in {PROGRAM_DATA})"]


def reload() -> None:
    """Ask the running service to re-read its configuration."""
    _require_admin()
    load_service_config()  # report a broken file here rather than only in the service log
    win32serviceutil.ControlService(SERVICE_NAME, win32service.SERVICE_CONTROL_PARAMCHANGE)


def state() -> str | None:
    """'running', 'stopped', ... or None when the service is not installed."""
    if win32serviceutil is None:
        return None
    try:
        status = win32serviceutil.QueryServiceStatus(SERVICE_NAME)[1]
    except win32service.error:
        return None
    return {
        win32service.SERVICE_STOPPED: "stopped",
        win32service.SERVICE_START_PENDING: "starting",
        win32service.SERVICE_STOP_PENDING: "stopping",
        win32service.SERVICE_RUNNING: "running",
    }.get(status, str(status))


def _stop_and_wait(svc) -> None:  # noqa: ANN001
    if win32service.QueryServiceStatus(svc)[1] != win32service.SERVICE_STOPPED:
        try:
            win32service.ControlService(svc, win32service.SERVICE_CONTROL_STOP)
        except win32service.error:
            pass
        _wait_for(svc, win32service.SERVICE_STOPPED, 45)


def _wait_for(svc, wanted: int, seconds: float) -> None:  # noqa: ANN001
    deadline = time.monotonic() + seconds
    while win32service.QueryServiceStatus(svc)[1] != wanted:
        if time.monotonic() > deadline:
            raise ServiceError("the service did not change state in time; see upsguard.log")
        time.sleep(0.5)
