"""Settings window (tkinter). Runs as an administrator: the service executes the chosen script as
SYSTEM, so only administrators may choose it (see ``winsec``).

Saving validates the values, writes config.toml in one step, keeps it readable by
administrators only (it holds the Telegram token) and asks the running service to reload it.
"""

from __future__ import annotations

import copy
import ctypes
import queue
import threading
import tkinter as tk
from dataclasses import dataclass
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from typing import Callable

from . import service
from .config import DEFAULT_CONFIG_PATH, SCRIPTS_DIR, Config, ConfigError, load, save, windows_user
from .i18n import tr


@dataclass(frozen=True)
class Field:
    section: str
    key: str
    kind: type  # bool, int, float or str

    @property
    def name(self) -> str:
        return f"{self.section}.{self.key}"


FIELDS = [
    Field("shutdown", "enabled", bool),
    Field("shutdown", "on_battery_minutes", float),
    Field("shutdown", "min_battery_percent", int),
    Field("shutdown", "on_low_battery_flag", bool),
    Field("shutdown", "warning_seconds", int),
    Field("shutdown", "nas_script", str),
    Field("shutdown", "nas_timeout", float),
    Field("telegram", "bot_token", str),
    Field("telegram", "chat_id", str),
    Field("telegram", "prefix", str),
    Field("telegram", "heartbeat_time", str),
    Field("desktop", "enabled", bool),
    Field("desktop", "timeout", int),
    Field("alerts", "overload_percent", int),
    Field("alerts", "overtemp_celsius", float),
    Field("alerts", "confirm_seconds", float),
    Field("ups", "poll_interval", float),
    Field("ups", "comm_lost_after", float),
    Field("log", "history_interval", float),
    Field("battery", "capacity_ah", float),
    Field("battery", "rated_watts", float),
]
BY_NAME = {f.name: f for f in FIELDS}


def label_key(f: Field) -> str:
    return {"desktop.enabled": "desktop_enabled", "desktop.timeout": "desktop_timeout"}.get(f.name, f.key)


def config_to_form(cfg: Config) -> dict[str, object]:
    return {f.name: getattr(getattr(cfg, f.section), f.key) for f in FIELDS}


def _number(text: str, kind: type) -> float | int:
    text = text.strip().replace(",", ".")  # "2,5" is how Brazilians write 2.5
    if kind is int:
        value = float(text)
        if value != int(value):
            raise ValueError(text)
        return int(value)
    return float(text)


def form_to_config(form: dict[str, object], base: Config) -> Config:
    """Apply the form values to a copy of ``base`` (settings not on the form are kept).
    Raises ConfigError naming the field for a bad number, or for an invalid combination."""
    cfg = copy.deepcopy(base)
    for f in FIELDS:
        raw = form[f.name]
        if f.kind is bool:
            value: object = bool(raw)
        elif f.kind is str:
            value = str(raw).strip()
        else:
            try:
                value = _number(str(raw), f.kind)
            except ValueError:
                raise ConfigError(tr("invalid_number", field=tr(label_key(f)))) from None
        setattr(getattr(cfg, f.section), f.key, value)
    from .config import validate

    validate(cfg)
    return cfg


def script_message(path: str) -> tuple[str, str]:
    """(text, colour) describing whether the service will run ``path``."""
    if not path.strip():
        return tr("script_none"), "gray25"
    from .winsec import script_problem

    problem = script_problem(path.strip())
    if problem:
        return tr("script_warn", problem=problem), "firebrick"
    return tr("script_ok"), "darkgreen"


class SettingsWindow:
    def __init__(self, root: tk.Tk, path: Path = DEFAULT_CONFIG_PATH) -> None:
        self.root = root
        self.path = path
        self.load_error = ""
        try:
            self.base = load(path)
        except (ConfigError, OSError) as exc:
            self.base = Config()
            self.load_error = str(exc)
        self.vars: dict[str, tk.Variable] = {}
        self.results: queue.Queue[Callable[[], None]] = queue.Queue()

        root.title(tr("title"))
        root.resizable(False, False)
        outer = ttk.Frame(root, padding=10)
        outer.pack(fill="both", expand=True)
        notebook = ttk.Notebook(outer)
        notebook.pack(fill="both", expand=True)
        notebook.enable_traversal()  # Ctrl+Tab / Ctrl+Shift+Tab switch tabs
        notebook.add(self._shutdown_tab(notebook), text=tr("tab_shutdown"))
        notebook.add(self._alerts_tab(notebook), text=tr("tab_alerts"))
        notebook.add(self._ups_tab(notebook), text=tr("tab_ups"))

        bottom = ttk.Frame(outer, padding=(0, 10, 0, 0))
        bottom.pack(fill="x")
        self.state_label = ttk.Label(bottom, text="")
        self.state_label.pack(side="left")
        # Windows' usual order: OK, Cancel, Apply. Apply is greyed out until something changes.
        self.apply_button = ttk.Button(bottom, text=tr("apply"), command=self.apply, state="disabled")
        self.apply_button.pack(side="right")
        ttk.Button(bottom, text=tr("cancel"), command=self.close).pack(side="right", padx=(0, 6))
        ttk.Button(bottom, text=tr("ok"), command=self.ok, default="active").pack(side="right", padx=(0, 6))
        self._refresh_state()

        self._set_form(config_to_form(self.base))
        self.saved_form = self._form()
        for var in self.vars.values():
            var.trace_add("write", lambda *_: self._update_apply())
        root.protocol("WM_DELETE_WINDOW", self.close)
        root.bind("<Return>", lambda _e: self.ok())
        root.bind("<Escape>", lambda _e: self.close())
        root.after(100, self._poll_results)
        if self.load_error:
            messagebox.showerror(tr("error"), self.load_error, parent=root)

    # -- layout -------------------------------------------------------------------------

    def _var(self, name: str) -> tk.Variable:
        if name not in self.vars:
            self.vars[name] = tk.BooleanVar() if BY_NAME[name].kind is bool else tk.StringVar()
        return self.vars[name]

    def _check(self, parent: ttk.Frame, name: str, row: int, text_key: str | None = None) -> None:
        ttk.Checkbutton(parent, text=tr(text_key or label_key(BY_NAME[name])), variable=self._var(name)).grid(
            row=row, column=0, columnspan=3, sticky="w", pady=2
        )

    def _entry(self, parent: ttk.Frame, name: str, row: int, width: int = 8, **kw: object) -> ttk.Entry:
        ttk.Label(parent, text=tr(label_key(BY_NAME[name]))).grid(row=row, column=0, sticky="w", pady=2)
        entry = ttk.Entry(parent, textvariable=self._var(name), width=width, **kw)
        entry.grid(row=row, column=1, sticky="w", padx=(8, 0), pady=2)
        return entry

    def _frame(self, parent: ttk.Frame, title_key: str) -> ttk.LabelFrame:
        frame = ttk.LabelFrame(parent, text=tr(title_key), padding=8)
        frame.pack(fill="x", pady=(0, 8))
        return frame

    def _shutdown_tab(self, notebook: ttk.Notebook) -> ttk.Frame:
        tab = ttk.Frame(notebook, padding=10)
        top = ttk.Frame(tab)
        top.pack(fill="x", pady=(0, 8))
        self._check(top, "shutdown.enabled", 0, "enabled")
        ttk.Label(top, text=tr("enabled_hint"), foreground="gray25").grid(row=1, column=0, columnspan=3, sticky="w")
        self._entry(top, "shutdown.on_battery_minutes", 2)
        self._entry(top, "shutdown.min_battery_percent", 3)
        self._check(top, "shutdown.on_low_battery_flag", 4)
        self._entry(top, "shutdown.warning_seconds", 5)
        ttk.Label(top, text=tr("ups_never_off"), foreground="gray25").grid(
            row=6, column=0, columnspan=3, sticky="w", pady=(4, 0)
        )

        frame = self._frame(tab, "script_frame")
        ttk.Label(frame, text=tr("script")).grid(row=0, column=0, sticky="w")
        path_row = ttk.Frame(frame)
        path_row.grid(row=1, column=0, columnspan=3, sticky="we", pady=2)
        ttk.Entry(path_row, textvariable=self._var("shutdown.nas_script"), width=58).pack(side="left")
        ttk.Button(path_row, text=tr("browse"), command=self._browse).pack(side="left", padx=(6, 0))
        ttk.Button(path_row, text=tr("clear"), command=lambda: self._var("shutdown.nas_script").set("")).pack(
            side="left", padx=(6, 0)
        )
        self.script_label = ttk.Label(frame, text="", wraplength=560)
        self.script_label.grid(row=2, column=0, columnspan=3, sticky="w", pady=(2, 6))
        self._entry(frame, "shutdown.nas_timeout", 3)
        self._var("shutdown.nas_script").trace_add("write", lambda *_: self._update_script_label())
        return tab

    def _alerts_tab(self, notebook: ttk.Notebook) -> ttk.Frame:
        tab = ttk.Frame(notebook, padding=10)
        frame = self._frame(tab, "telegram_frame")
        token = self._entry(frame, "telegram.bot_token", 0, width=50, show="•")
        self.show_token = tk.BooleanVar(value=False)
        ttk.Checkbutton(
            frame, text=tr("show"), variable=self.show_token,
            command=lambda: token.configure(show="" if self.show_token.get() else "•"),
        ).grid(row=0, column=2, sticky="w", padx=(6, 0))  # fmt: skip
        self._entry(frame, "telegram.chat_id", 1, width=20)
        ttk.Button(frame, text=tr("detect"), command=self._detect).grid(row=1, column=2, sticky="w", padx=(6, 0))
        ttk.Label(frame, text=tr("detect_hint"), foreground="gray25").grid(row=2, column=0, columnspan=3, sticky="w")
        self._entry(frame, "telegram.prefix", 3, width=12)
        self._entry(frame, "telegram.heartbeat_time", 4)
        ttk.Button(frame, text=tr("send_test"), command=self._send_test).grid(row=5, column=0, sticky="w", pady=(6, 0))

        frame = self._frame(tab, "desktop_frame")
        self._check(frame, "desktop.enabled", 0)
        self._entry(frame, "desktop.timeout", 1)

        frame = self._frame(tab, "alerts_frame")
        self._entry(frame, "alerts.overload_percent", 0)
        self._entry(frame, "alerts.overtemp_celsius", 1)
        self._entry(frame, "alerts.confirm_seconds", 2)
        return tab

    def _ups_tab(self, notebook: ttk.Notebook) -> ttk.Frame:
        tab = ttk.Frame(notebook, padding=10)
        frame = self._frame(tab, "ups_frame")
        self._entry(frame, "ups.poll_interval", 0)
        self._entry(frame, "ups.comm_lost_after", 1)
        self._entry(frame, "log.history_interval", 2)
        frame = self._frame(tab, "battery_frame")
        self._entry(frame, "battery.capacity_ah", 0)
        self._entry(frame, "battery.rated_watts", 1)
        return tab

    # -- form ---------------------------------------------------------------------------

    def _set_form(self, form: dict[str, object]) -> None:
        for name, value in form.items():
            var = self._var(name)
            if BY_NAME[name].kind is bool:
                var.set(bool(value))
            elif isinstance(value, float) and value == int(value):
                var.set(str(int(value)))  # "2", not "2.0"
            else:
                var.set(str(value))

    def _form(self) -> dict[str, object]:
        return {name: var.get() for name, var in self.vars.items()}

    def _update_script_label(self) -> None:
        text, colour = script_message(self._var("shutdown.nas_script").get())
        self.script_label.configure(text=text, foreground=colour)

    def _refresh_state(self) -> None:
        state = service.state()
        word = {"running": tr("state_running"), "stopped": tr("state_stopped"), None: tr("state_none")}
        self.state_label.configure(text=tr("service_state", state=word.get(state, state)))

    def _browse(self) -> None:
        current = self._var("shutdown.nas_script").get()
        path = filedialog.askopenfilename(
            parent=self.root,
            initialdir=str(Path(current).parent) if current else str(SCRIPTS_DIR),
            filetypes=[("Scripts / programs", "*.bat *.cmd *.exe"), ("*", "*.*")],
        )
        if path:
            self._var("shutdown.nas_script").set(str(Path(path)))

    # -- actions ------------------------------------------------------------------------

    @property
    def _is_service_config(self) -> bool:
        """Editing the service's own config.toml (not a test copy opened with --config)."""
        return self.path.resolve() == DEFAULT_CONFIG_PATH.resolve()

    def _dirty(self) -> bool:
        return self._form() != self.saved_form

    def _update_apply(self) -> None:
        self.apply_button.configure(state="normal" if self._dirty() else "disabled")

    def _save(self) -> bool:
        """Validate, write and hand the settings to the service. False (after showing why) if not."""
        try:
            cfg = form_to_config(self._form(), self.base)
            save(cfg, self.path, saved_by=windows_user())  # the service logs who changed what
            if self._is_service_config:
                # The service's file holds the token: administrators only. Another file (a
                # test copy opened with --config) keeps the permissions it had.
                from .winsec import protect_secret_file

                protect_secret_file(self.path)
        except (ConfigError, OSError) as exc:
            messagebox.showerror(tr("error"), str(exc), parent=self.root)
            return False
        self.base = cfg
        self.saved_form = self._form()
        self._update_apply()
        if self._is_service_config and service.state() == "running":
            try:
                service.reload()
            except Exception as exc:  # noqa: BLE001 - pywintypes.error
                messagebox.showwarning(tr("title"), f"{tr('saved')}\n{exc}", parent=self.root)
        self._refresh_state()
        return True

    def apply(self) -> None:
        if self._dirty() and self._save():
            self.state_label.configure(text=self._applied_text())

    def ok(self) -> None:
        if not self._dirty() or self._save():
            self.root.destroy()

    def close(self) -> None:
        """Cancel / X / Esc: close without saving, as Windows dialogs do."""
        self.root.destroy()

    def _applied_text(self) -> str:
        if not self._is_service_config:
            return tr("saved")
        return tr("saved_reloaded") if service.state() == "running" else tr("saved_not_running")

    def _in_background(self, work: Callable[[], str], ok_title: str) -> None:
        """Run ``work`` (network) off the UI thread; show its text, or its error."""
        self.root.configure(cursor="watch")

        def run() -> None:
            try:
                text = work()
                self.results.put(lambda: messagebox.showinfo(ok_title, text, parent=self.root))
            except Exception as exc:  # noqa: BLE001
                message = str(exc)
                self.results.put(lambda: messagebox.showerror(tr("error"), message, parent=self.root))

        threading.Thread(target=run, daemon=True).start()

    def _poll_results(self) -> None:
        try:
            while True:
                show = self.results.get_nowait()
                self.root.configure(cursor="")
                show()
        except queue.Empty:
            pass
        self.root.after(100, self._poll_results)

    def _detect(self) -> None:
        from .notify import detect_chats

        token = self._var("telegram.bot_token").get().strip()
        if not token:
            messagebox.showwarning(tr("title"), tr("need_token"), parent=self.root)
            return

        def work() -> str:
            chats = detect_chats(token)
            if not chats:
                return tr("no_chats")
            chat_id, name = chats[0]
            self.results.put(lambda: self._var("telegram.chat_id").set(chat_id))
            return tr("chat_found", name=name, id=chat_id)

        self._in_background(work, tr("detect"))

    def _send_test(self) -> None:
        from .notify import send_telegram

        try:
            cfg = form_to_config(self._form(), self.base)
        except ConfigError as exc:
            messagebox.showerror(tr("error"), str(exc), parent=self.root)
            return
        if not cfg.telegram.enabled:
            messagebox.showwarning(tr("title"), tr("need_token_chat"), parent=self.root)
            return

        def work() -> str:
            prefix = cfg.telegram.prefix
            text = tr("test_message")
            send_telegram(cfg.telegram, f"{prefix}: {text}" if prefix else text)
            return tr("test_sent")

        self._in_background(work, tr("send_test"))


def run(path: Path = DEFAULT_CONFIG_PATH) -> int:
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)  # sharp text on scaled displays
    except (AttributeError, OSError):
        pass
    root = tk.Tk()
    window = SettingsWindow(root, path)
    window._update_script_label()
    root.mainloop()
    return 0
