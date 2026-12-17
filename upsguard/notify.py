"""Telegram messages and desktop pop-ups."""

from __future__ import annotations

import ctypes
import http.client
import json
import logging
import queue
import socket
import ssl
import subprocess
import threading
import time
from ctypes import wintypes

from .config import DesktopSettings, TelegramSettings

log = logging.getLogger(__name__)


# -- Telegram ------------------------------------------------------------------------


class TelegramError(Exception):
    def __init__(self, message: str, retryable: bool) -> None:
        super().__init__(message)
        self.retryable = retryable


class _IPv4HTTPSConnection(http.client.HTTPSConnection):
    """Resolves the host to IPv4 only: avoids long timeouts on networks with broken IPv6."""

    def connect(self) -> None:
        family, socktype, proto, _, addr = socket.getaddrinfo(
            self.host, self.port, socket.AF_INET, socket.SOCK_STREAM
        )[0]
        sock = socket.socket(family, socktype, proto)
        sock.settimeout(self.timeout)
        try:
            sock.connect(addr)
            self.sock = self._context.wrap_socket(sock, server_hostname=self.host)  # type: ignore[attr-defined]
        except BaseException:
            sock.close()
            raise


def _telegram_call(token: str, method: str, payload: dict, timeout: float) -> dict:
    """One Bot API call. Raises TelegramError (retryable for network errors and HTTP 429/5xx)."""
    body = json.dumps(payload).encode("utf-8")
    conn = _IPv4HTTPSConnection("api.telegram.org", timeout=timeout, context=ssl.create_default_context())
    try:
        conn.request("POST", f"/bot{token}/{method}", body=body, headers={"Content-Type": "application/json"})
        resp = conn.getresponse()
        data = resp.read()
    except (OSError, http.client.HTTPException) as exc:
        raise TelegramError(f"network error: {exc}", retryable=True) from exc
    finally:
        conn.close()
    if resp.status != 200:
        detail = data[:200].decode("utf-8", errors="replace")
        raise TelegramError(f"HTTP {resp.status}: {detail}", retryable=resp.status == 429 or resp.status >= 500)
    try:
        return json.loads(data)
    except ValueError as exc:
        raise TelegramError(f"unexpected reply: {exc}", retryable=True) from exc


def send_telegram(settings: TelegramSettings, text: str) -> None:
    """One attempt. Raises TelegramError (retryable for network errors and HTTP 429/5xx)."""
    _telegram_call(settings.bot_token, "sendMessage", {"chat_id": settings.chat_id, "text": text}, settings.timeout)


def detect_chats(token: str, timeout: float = 15.0) -> list[tuple[str, str]]:
    """Chats that recently wrote to the bot (e.g. sent /start), newest first: [(chat id, name)].
    Saves the user from reading getUpdates by hand."""
    reply = _telegram_call(token, "getUpdates", {"allowed_updates": ["message"]}, timeout)
    chats: dict[str, str] = {}
    for update in reversed(reply.get("result", [])):
        chat = (update.get("message") or update.get("channel_post") or {}).get("chat") or {}
        if "id" not in chat:
            continue
        name = chat.get("title") or " ".join(filter(None, [chat.get("first_name"), chat.get("last_name")]))
        if chat.get("username"):
            name = f"{name} (@{chat['username']})" if name else f"@{chat['username']}"
        chats.setdefault(str(chat["id"]), name or str(chat["id"]))
    return list(chats.items())


class TelegramNotifier:
    """Queues messages and sends them from a background thread, with retries."""

    def __init__(self, settings: TelegramSettings, sender=send_telegram) -> None:  # noqa: ANN001
        self.settings = settings
        self._send = sender
        self._queue: queue.Queue[str | None] = queue.Queue()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        if self.settings.enabled and self._thread is None:
            self._thread = threading.Thread(target=self._run, name="telegram", daemon=True)
            self._thread.start()

    def notify(self, message: str) -> None:
        if not self.settings.enabled:
            return
        prefix = self.settings.prefix
        self._queue.put(f"{prefix}: {message}" if prefix else message)

    def close(self, timeout: float = 20.0) -> None:
        """Send what is queued (up to ``timeout`` seconds), then stop."""
        if self._thread is None:
            return
        self._queue.put(None)
        self._thread.join(timeout)
        self._thread = None

    def _run(self) -> None:
        while (text := self._queue.get()) is not None:
            self._deliver(text)

    def _deliver(self, text: str) -> None:
        attempts = max(1, self.settings.retries)
        for attempt in range(1, attempts + 1):
            try:
                self._send(self.settings, text)
                return
            except TelegramError as exc:
                if not exc.retryable or attempt == attempts:
                    log.error("telegram: giving up on %r: %s", text, exc)
                    return
                log.warning("telegram: attempt %d failed: %s", attempt, exc)
                time.sleep(self.settings.retry_delay)


# -- Desktop pop-up ------------------------------------------------------------------

MB_OK = 0x0
MB_ICONWARNING = 0x30
MB_ICONINFORMATION = 0x40
MB_SYSTEMMODAL = 0x1000
MB_SETFOREGROUND = 0x10000
NO_ACTIVE_SESSION = 0xFFFFFFFF


def _wts_send_message(title: str, message: str, style: int, timeout: int) -> bool:
    """WTSSendMessageW to the active console session: works from a service in Session 0."""
    kernel32 = ctypes.WinDLL("kernel32")
    wtsapi32 = ctypes.WinDLL("wtsapi32", use_last_error=True)
    kernel32.WTSGetActiveConsoleSessionId.restype = wintypes.DWORD
    session = kernel32.WTSGetActiveConsoleSessionId()
    if session == NO_ACTIVE_SESSION:
        return False
    fn = wtsapi32.WTSSendMessageW
    fn.argtypes = [
        wintypes.HANDLE, wintypes.DWORD,
        wintypes.LPWSTR, wintypes.DWORD,
        wintypes.LPWSTR, wintypes.DWORD,
        wintypes.DWORD, wintypes.DWORD,
        ctypes.POINTER(wintypes.DWORD), wintypes.BOOL,
    ]  # fmt: skip
    fn.restype = wintypes.BOOL
    response = wintypes.DWORD(0)
    ok = fn(
        None, session,
        title, len(title) * 2,
        message, len(message) * 2,
        style, timeout,
        ctypes.byref(response), False,  # don't wait: the monitor must keep polling
    )  # fmt: skip
    if not ok:
        log.warning("WTSSendMessage failed: error %d", ctypes.get_last_error())
    return bool(ok)


def _msg_exe(title: str, message: str, timeout: int) -> bool:
    try:
        subprocess.Popen(
            ["msg.exe", "*", f"/TIME:{timeout}", f"{title}\n\n{message}"],
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
        return True
    except OSError as exc:
        log.warning("msg.exe failed: %s", exc)
        return False


class DesktopNotifier:
    def __init__(self, settings: DesktopSettings) -> None:
        self.settings = settings

    def notify(self, text: str, title: str = "UPSGuard", info: bool = False) -> None:
        """``info``: good news, shown with the information icon instead of the warning one."""
        if not self.settings.enabled:
            return
        style = MB_OK | MB_SYSTEMMODAL | MB_SETFOREGROUND | (MB_ICONINFORMATION if info else MB_ICONWARNING)
        message = text
        try:
            if _wts_send_message(title, message, style, self.settings.timeout):
                return
        except OSError as exc:
            log.warning("desktop pop-up failed: %s", exc)
        _msg_exe(title, message, self.settings.timeout)
