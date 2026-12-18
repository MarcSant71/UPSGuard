"""Tray icon (``upsguardw.exe tray``): runs as the logged-in user, never as administrator.

It only reads ``C:\\ProgramData\\UPSGuard\\Data\\status.json`` (written by the service) every few
seconds; it does not talk to the UPS, so it never competes with the service. The menu opens the
status, the settings window (which asks for administrator rights itself) and the log.
"""

from __future__ import annotations

import ctypes
import datetime as dt
import logging
import os
import subprocess
import sys
from pathlib import Path

import win32api
import win32con
import win32event
import win32gui
import winerror

from . import service
from .config import DATA_DIR, PROGRAM_DATA
from .i18n import tr
from .tray_view import View, make_view, read_status, status_text

log = logging.getLogger(__name__)

ASSETS = Path(__file__).resolve().parent / "assets"
REFRESH_MS = 5000
WM_TRAY = win32con.WM_USER + 20
ID_STATUS, ID_SETTINGS, ID_LOG, ID_FOLDER, ID_EXIT = range(1023, 1028)
MUTEX_NAME = "Local\\UPSGuardTray"


class Tray:
    def __init__(self) -> None:
        self.view: View | None = None
        self.doc: dict | None = None
        self.icons: dict[str, int] = {}
        # Explorer broadcasts this when it restarts: the icon must be added again.
        self.taskbar_created = win32gui.RegisterWindowMessage("TaskbarCreated")
        wc = win32gui.WNDCLASS()
        wc.hInstance = win32api.GetModuleHandle(None)
        wc.lpszClassName = "UPSGuardTray"
        wc.lpfnWndProc = {
            WM_TRAY: self._on_tray,
            win32con.WM_TIMER: self._on_timer,
            win32con.WM_COMMAND: self._on_command,
            win32con.WM_DESTROY: self._on_destroy,
            self.taskbar_created: self._on_taskbar_created,
        }
        win32gui.RegisterClass(wc)
        self.hwnd = win32gui.CreateWindow(
            wc.lpszClassName, "UPSGuard", 0, 0, 0, 0, 0, 0, 0, wc.hInstance, None
        )
        self._add_icon()
        ctypes.windll.user32.SetTimer(self.hwnd, 1, REFRESH_MS, None)  # WM_TIMER every 5 s

    # -- icon ---------------------------------------------------------------------------

    def _icon(self, name: str) -> int:
        if name not in self.icons:
            size = win32api.GetSystemMetrics(win32con.SM_CXSMICON)
            self.icons[name] = win32gui.LoadImage(
                0, str(ASSETS / f"{name}.ico"), win32con.IMAGE_ICON, size, size, win32con.LR_LOADFROMFILE
            )
        return self.icons[name]

    def _refresh_view(self) -> View:
        self.doc = read_status()
        self.view = make_view(self.doc, dt.datetime.now(), service.state())
        return self.view

    def _data(self, view: View) -> tuple:
        flags = win32gui.NIF_ICON | win32gui.NIF_MESSAGE | win32gui.NIF_TIP
        return (self.hwnd, 0, flags, WM_TRAY, self._icon(view.icon), view.tooltip)

    def _add_icon(self) -> None:
        win32gui.Shell_NotifyIcon(win32gui.NIM_ADD, self._data(self._refresh_view()))

    def _update(self) -> None:
        old = self.view
        new = self._refresh_view()
        if new != old:
            try:
                win32gui.Shell_NotifyIcon(win32gui.NIM_MODIFY, self._data(new))
            except win32gui.error:  # icon lost (Explorer restarting): add it again
                self._add_icon()

    # -- messages -----------------------------------------------------------------------

    def _on_timer(self, hwnd: int, msg: int, wparam: int, lparam: int) -> int:
        self._update()
        return 0

    def _on_taskbar_created(self, hwnd: int, msg: int, wparam: int, lparam: int) -> int:
        self._add_icon()
        return 0

    def _on_tray(self, hwnd: int, msg: int, wparam: int, lparam: int) -> int:
        if lparam == win32con.WM_LBUTTONDBLCLK:
            self._show_status()
        elif lparam in (win32con.WM_RBUTTONUP, win32con.WM_LBUTTONUP):
            self._show_menu()
        return 0

    def _show_menu(self) -> None:
        menu = win32gui.CreatePopupMenu()
        for item_id, key in (
            (ID_STATUS, "menu_status"),
            (ID_SETTINGS, "menu_settings"),
            (ID_LOG, "menu_log"),
            (ID_FOLDER, "menu_folder"),
        ):
            win32gui.AppendMenu(menu, win32con.MF_STRING, item_id, tr(key))
        win32gui.AppendMenu(menu, win32con.MF_SEPARATOR, 0, "")
        win32gui.AppendMenu(menu, win32con.MF_STRING, ID_EXIT, tr("menu_exit"))
        win32gui.SetMenuDefaultItem(menu, ID_STATUS, False)
        x, y = win32gui.GetCursorPos()
        win32gui.SetForegroundWindow(self.hwnd)  # so the menu closes when clicking elsewhere
        win32gui.TrackPopupMenu(menu, win32con.TPM_LEFTALIGN | win32con.TPM_BOTTOMALIGN, x, y, 0, self.hwnd, None)
        win32gui.PostMessage(self.hwnd, win32con.WM_NULL, 0, 0)
        win32gui.DestroyMenu(menu)

    def _on_command(self, hwnd: int, msg: int, wparam: int, lparam: int) -> int:
        item = win32api.LOWORD(wparam)
        if item == ID_STATUS:
            self._show_status()
        elif item == ID_SETTINGS:
            self._start([*service.gui_command(), "settings"])
        elif item == ID_LOG:
            self._open(DATA_DIR / "upsguard.log")
        elif item == ID_FOLDER:
            self._open(PROGRAM_DATA)
        elif item == ID_EXIT:
            win32gui.DestroyWindow(self.hwnd)
        return 0

    def _on_destroy(self, hwnd: int, msg: int, wparam: int, lparam: int) -> int:
        try:
            win32gui.Shell_NotifyIcon(win32gui.NIM_DELETE, (self.hwnd, 0))
        except win32gui.error:
            pass
        win32gui.PostQuitMessage(0)
        return 0

    # -- actions ------------------------------------------------------------------------

    def _show_status(self) -> None:
        view = self._refresh_view()
        win32api.MessageBox(self.hwnd, status_text(view, self.doc), tr("status_title"), win32con.MB_ICONINFORMATION)

    @staticmethod
    def _start(command: list[str]) -> None:
        cwd = None if getattr(sys, "frozen", False) else str(Path(__file__).resolve().parent.parent)
        subprocess.Popen(command, cwd=cwd, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))

    @staticmethod
    def _open(path: Path) -> None:
        try:
            os.startfile(path)  # noqa: S606 - our own data folder / log
        except OSError as exc:
            log.warning("could not open %s: %s", path, exc)


def run() -> int:
    mutex = win32event.CreateMutex(None, False, MUTEX_NAME)  # noqa: F841 - held until exit
    if win32api.GetLastError() == winerror.ERROR_ALREADY_EXISTS:
        return 0  # already running for this user
    Tray()
    win32gui.PumpMessages()
    return 0
