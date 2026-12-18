"""Install and uninstall UPSGuard without a setup program of its own.

UPSGuard is distributed as a zip: a folder with the official embeddable Python (python.exe and
pythonw.exe, signed by the Python Software Foundation, renamed upsguard.exe / upsguardw.exe)
plus UPSGuard's .py files, and ``Instalar.cmd``. Every program that runs is signed, so Smart
App Control has nothing unsigned to block; an unsigned setup.exe was blocked.

``upsguard setup`` (run from the extracted folder, as an administrator):
  copies the folder to C:\\Program Files\\UPSGuard, registers and starts the service, starts the
  tray icon at every logon, creates the Start menu shortcuts and the entry in Settings > Apps.
  Upgrades are the same command run from a newer zip; the configuration in
  C:\\ProgramData\\UPSGuard is kept. It also cleans up what the old Inno Setup installer left.
``upsguard uninstall`` (Settings > Apps, or the Start menu shortcut) undoes all of it.
"""

from __future__ import annotations

import ctypes
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

from . import __version__, service
from .config import DATA_DIR, PROGRAM_DATA, SCRIPTS_DIR
from .i18n import REGISTRY_KEY, set_language, tr

APP_DIR = Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "UPSGuard"
START_MENU = Path(os.environ.get("ProgramData", r"C:\ProgramData")) / r"Microsoft\Windows\Start Menu\Programs\UPSGuard"
RUN_KEY = r"SOFTWARE\Microsoft\Windows\CurrentVersion\Run"
UNINSTALL_KEY = r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\UPSGuard"
# What the Inno Setup installer of 0.1.x registered and left in the program folder.
INNO_UNINSTALL_KEY = r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\{8D3B6E2A-4C1F-4E8B-9A7D-5F2C1B0E6A93}_is1"
OLD_LAYOUT = ("_internal", "upsguard", "Lib", "tkinter", "tcl")  # replaced as a whole
CONSOLE, WINDOWED = "upsguard.exe", "upsguardw.exe"

MB_OK, MB_YESNO, MB_ICONINFORMATION, MB_ICONERROR, MB_ICONQUESTION = 0x0, 0x4, 0x40, 0x10, 0x20
MB_DEFBUTTON2, MB_SETFOREGROUND, IDYES = 0x100, 0x10000, 6


# -- small helpers ------------------------------------------------------------------------


def _message(text: str, style: int = MB_OK | MB_ICONINFORMATION) -> int:
    return ctypes.windll.user32.MessageBoxW(None, text, tr("setup_title"), style | MB_SETFOREGROUND)


def _say(text: str) -> None:
    if sys.stdout is not None:
        print(text, flush=True)


def _run(command: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(command, capture_output=True, text=True, creationflags=subprocess.CREATE_NO_WINDOW)


def _elevate(arguments: list[str], console: bool) -> int:
    """Start this command again as an administrator (Windows asks); 0 if it was started."""
    exe = Path(sys.executable).with_name(CONSOLE if console else WINDOWED)
    if not exe.exists():
        exe = Path(sys.executable)
    params = subprocess.list2cmdline(["-m", "upsguard", *arguments])
    result = ctypes.windll.shell32.ShellExecuteW(None, "runas", str(exe), params, str(exe.parent), 1)
    return 0 if result > 32 else 1  # 5: the user said No


def _set_value(root: int, key: str, name: str, value: str | int) -> None:
    import winreg

    with winreg.CreateKeyEx(root, key, 0, winreg.KEY_SET_VALUE | winreg.KEY_WOW64_64KEY) as k:
        kind = winreg.REG_DWORD if isinstance(value, int) else winreg.REG_SZ
        winreg.SetValueEx(k, name, 0, kind, value)


def _delete_value(key: str, name: str) -> None:
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key, 0, winreg.KEY_SET_VALUE | winreg.KEY_WOW64_64KEY) as k:
            winreg.DeleteValue(k, name)
    except OSError:
        pass


def _delete_key(key: str, view: int = 0) -> None:
    import winreg

    try:
        winreg.DeleteKeyEx(winreg.HKEY_LOCAL_MACHINE, key, (view or winreg.KEY_WOW64_64KEY), 0)
    except OSError:
        pass


def tray_command(app: Path = APP_DIR) -> str:
    """The value of the Run entry: the tray icon at every logon."""
    return f'"{app / WINDOWED}" -m upsguard tray'


def uninstall_values(app: Path = APP_DIR, size_kb: int = 0) -> dict[str, str | int]:
    """The entry in Settings > Apps."""
    return {
        "DisplayName": "UPSGuard",
        "DisplayVersion": __version__,
        "Publisher": "UPSGuard",
        "DisplayIcon": str(app / "upsguard" / "assets" / "online.ico"),
        "InstallLocation": str(app),
        "UninstallString": f'"{app / WINDOWED}" -m upsguard uninstall',
        "URLInfoAbout": "https://github.com/MarcSant71/UPSGuard",
        "HelpLink": "https://github.com/MarcSant71/UPSGuard/issues",
        "EstimatedSize": size_kb,
        "NoModify": 1,
        "NoRepair": 1,
    }


def shortcuts(app: Path = APP_DIR) -> list[tuple[str, str, str]]:
    """(file name, target, arguments) of the Start menu shortcuts, in the chosen language."""
    exe = str(app / WINDOWED)
    return [
        (tr("sc_settings"), exe, "-m upsguard settings"),
        (tr("sc_tray"), exe, "-m upsguard tray"),
        (tr("sc_data"), str(DATA_DIR), ""),
        (tr("sc_scripts"), str(SCRIPTS_DIR), ""),
        (tr("sc_uninstall"), exe, "-m upsguard uninstall"),
    ]


def _stop_trays() -> None:
    """Close every tray icon / settings window, except this process."""
    _run(["taskkill", "/F", "/IM", WINDOWED, "/FI", f"PID ne {os.getpid()}"])


def _stop_service() -> None:
    if service.state() not in (None, "stopped"):
        _run(["net", "stop", service.SERVICE_NAME])


# -- setup --------------------------------------------------------------------------------


def _choose_language() -> str:
    """The language kept from a previous install, else asked (Portuguese / English)."""
    from .i18n import _installed_language

    kept = _installed_language()
    if kept:
        return kept
    import tkinter as tk

    choice = {"lang": "pt"}
    root = tk.Tk()
    root.title("UPSGuard")
    root.resizable(False, False)
    tk.Label(root, text="Selecione o idioma / Select the language:", padx=20, pady=12).pack()
    row = tk.Frame(root, padx=20, pady=10)
    row.pack()

    def pick(lang: str) -> None:
        choice["lang"] = lang
        root.destroy()

    tk.Button(row, text="Português (Brasil)", width=18, command=lambda: pick("pt")).pack(side="left", padx=5)
    tk.Button(row, text="English", width=18, command=lambda: pick("en")).pack(side="left", padx=5)
    root.protocol("WM_DELETE_WINDOW", lambda: pick(""))
    root.attributes("-topmost", True)
    root.mainloop()
    return choice["lang"]


def _create_shortcuts(app: Path) -> None:
    import win32com.client

    if START_MENU.exists():
        shutil.rmtree(START_MENU, ignore_errors=True)  # names change with the language
    START_MENU.mkdir(parents=True, exist_ok=True)
    shell = win32com.client.Dispatch("WScript.Shell")
    icon = str(app / "upsguard" / "assets" / "online.ico")
    for name, target, arguments in shortcuts(app):
        link = shell.CreateShortcut(str(START_MENU / f"{name}.lnk"))
        link.TargetPath = target
        link.Arguments = arguments
        if arguments:
            link.WorkingDirectory = str(app)
            link.IconLocation = icon
        link.Save()


def _copy_program(source: Path, app: Path) -> None:
    for name in OLD_LAYOUT:
        if (app / name).exists():
            shutil.rmtree(app / name)
    for name in ("unins000.exe", "unins000.dat", "config.example.toml", "README.md"):
        (app / name).unlink(missing_ok=True)  # left by the 0.1.x installer
    _delete_key(INNO_UNINSTALL_KEY)
    shutil.copytree(source, app, dirs_exist_ok=True)


def _start_tray_as_user(app: Path) -> None:
    """Start the tray icon without administrator rights: Explorer opens the shortcut."""
    link = START_MENU / f"{tr('sc_tray')}.lnk"
    subprocess.Popen(["explorer.exe", str(link)])


def setup(source: Path | None = None, app: Path = APP_DIR) -> int:
    if not service.is_admin():
        return _elevate(["setup"], console=True)
    lang = _choose_language()
    if not lang:
        return 1
    set_language(lang)
    source = source or Path(sys.executable).parent
    try:
        _say(tr("setup_stopping"))
        _stop_service()
        _stop_trays()
        time.sleep(1)  # let Windows release the files of the stopped programs
        if source.resolve() != app.resolve():
            _say(tr("setup_copying", path=app))
            _copy_program(source, app)
        import winreg

        _set_value(winreg.HKEY_LOCAL_MACHINE, REGISTRY_KEY, "Language", lang)
        _say(tr("setup_service"))
        result = _run([str(app / CONSOLE), "-m", "upsguard", "service", "install"])
        if result.returncode != 0:
            raise RuntimeError((result.stderr or result.stdout).strip() or f"code {result.returncode}")
        _say(tr("setup_shortcuts"))
        _set_value(winreg.HKEY_LOCAL_MACHINE, RUN_KEY, "UPSGuard", tray_command(app))
        _create_shortcuts(app)
        size_kb = sum(f.stat().st_size for f in app.rglob("*") if f.is_file()) // 1024
        for name, value in uninstall_values(app, size_kb).items():
            _set_value(winreg.HKEY_LOCAL_MACHINE, UNINSTALL_KEY, name, value)
        _start_tray_as_user(app)
    except Exception as exc:  # noqa: BLE001 - shown to the person installing
        _message(tr("setup_failed", error=exc), MB_OK | MB_ICONERROR)
        return 1
    if _message(tr("setup_done", version=__version__), MB_YESNO | MB_ICONINFORMATION) == IDYES:
        subprocess.Popen([str(app / WINDOWED), "-m", "upsguard", "settings"], cwd=str(app))
    return 0


# -- uninstall ----------------------------------------------------------------------------


def uninstall(app: Path = APP_DIR) -> int:
    if not service.is_admin():
        return _elevate(["uninstall"], console=False)
    if _message(tr("uninstall_confirm"), MB_YESNO | MB_ICONQUESTION | MB_DEFBUTTON2) != IDYES:
        return 1
    _stop_trays()
    try:
        service.remove()
    except Exception as exc:  # noqa: BLE001 - keep removing the rest
        _message(tr("setup_failed", error=exc), MB_OK | MB_ICONERROR)
    _delete_value(RUN_KEY, "UPSGuard")
    _delete_key(UNINSTALL_KEY)
    _delete_key(INNO_UNINSTALL_KEY)
    shutil.rmtree(START_MENU, ignore_errors=True)
    remove_data = _message(tr("uninstall_remove_data"), MB_YESNO | MB_ICONQUESTION | MB_DEFBUTTON2) == IDYES
    _delete_key(REGISTRY_KEY)
    if remove_data:
        shutil.rmtree(PROGRAM_DATA, ignore_errors=True)
    _message(tr("uninstall_done"))
    # This program runs from the folder being removed: a separate cmd deletes it once we exit.
    # CREATE_NO_WINDOW alone: cmd gets a hidden console that ping shares (with DETACHED_PROCESS,
    # cmd had no console and Windows opened a visible one for ping).
    hidden = subprocess.STARTUPINFO()
    hidden.dwFlags |= subprocess.STARTF_USESHOWWINDOW  # wShowWindow 0 = SW_HIDE
    subprocess.Popen(
        f'cmd /c ping -n 4 127.0.0.1 >nul & rmdir /s /q "{app}"',
        creationflags=subprocess.CREATE_NO_WINDOW,
        startupinfo=hidden,
        cwd=os.environ.get("SystemRoot", r"C:\Windows"),
    )
    return 0
