"""Windows permissions: protect UPSGuard's data folder and refuse scripts that non-admins can change.

The service runs as SYSTEM. Anything it executes, or reads its instructions from, must not be
writable by ordinary users, or any program they run could gain SYSTEM rights (ViewPower's
``C:\\ViewPower`` was writable by "Authenticated Users").

Well-known SIDs are used instead of names, which are translated ("Usuários", "Administradores").
"""

from __future__ import annotations

import logging
import os
import subprocess
from pathlib import Path

log = logging.getLogger(__name__)

SYSTEM = "S-1-5-18"
ADMINISTRATORS = "S-1-5-32-544"
USERS = "S-1-5-32-545"
TRUSTED_INSTALLER = "S-1-5-80-956008885-3418522649-1831038044-1853292631-2271478464"
CREATOR_OWNER = "S-1-3-0"
# Principals whose write access is fine: they are already as powerful as SYSTEM.
TRUSTED = {SYSTEM, ADMINISTRATORS, TRUSTED_INSTALLER, CREATOR_OWNER}


def _icacls(*args: str) -> None:
    exe = str(Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "icacls.exe")
    result = subprocess.run(
        [exe, *args], capture_output=True, text=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)
    )
    if result.returncode != 0:
        raise OSError(f"icacls {' '.join(args)} failed: {(result.stderr or result.stdout).strip()}")


def protect_data_dir(path: Path) -> None:
    """SYSTEM and Administrators: full control; Users: read only (status.json, logs).
    Inherited permissions are removed so a writable parent cannot leak in."""
    path.mkdir(parents=True, exist_ok=True)
    _icacls(
        str(path), "/inheritance:r", "/grant:r",
        f"*{SYSTEM}:(OI)(CI)F", f"*{ADMINISTRATORS}:(OI)(CI)F", f"*{USERS}:(OI)(CI)RX",
    )  # fmt: skip


def protect_secret_file(path: Path) -> None:
    """Only SYSTEM and Administrators can read it (the config holds the Telegram token)."""
    _icacls(str(path), "/inheritance:r", "/grant:r", f"*{SYSTEM}:F", f"*{ADMINISTRATORS}:F")


def untrusted_writers(path: Path) -> list[str]:
    """Accounts other than SYSTEM/Administrators that can modify ``path`` or its folder
    (replacing a file only needs write access to the folder). Empty list: safe."""
    import ntsecuritycon as con
    import win32security

    write_mask = (
        con.FILE_WRITE_DATA | con.FILE_APPEND_DATA | con.FILE_WRITE_EA | con.FILE_WRITE_ATTRIBUTES
        | con.FILE_ADD_FILE | con.FILE_ADD_SUBDIRECTORY | con.FILE_DELETE_CHILD
        | con.DELETE | con.WRITE_DAC | con.WRITE_OWNER | con.GENERIC_WRITE | con.GENERIC_ALL
    )  # fmt: skip
    found: list[str] = []
    for target in (path, path.parent):
        if not target.exists():
            continue
        sd = win32security.GetFileSecurity(str(target), win32security.DACL_SECURITY_INFORMATION)
        dacl = sd.GetSecurityDescriptorDacl()
        if dacl is None:  # no DACL at all: everyone has full access
            return [f"Everyone ({target})"]
        for i in range(dacl.GetAceCount()):
            ace = dacl.GetAce(i)  # ((type, flags), mask, [object GUIDs...,] sid)
            (ace_type, _flags), mask, sid = ace[0], ace[1], ace[-1]
            if ace_type != win32security.ACCESS_ALLOWED_ACE_TYPE or not mask & write_mask:
                continue
            sid_text = win32security.ConvertSidToStringSid(sid)
            if sid_text in TRUSTED:
                continue
            try:
                name, domain, _ = win32security.LookupAccountSid(None, sid)
                who = f"{domain}\\{name}" if domain else name
            except win32security.error:
                who = sid_text
            entry = f"{who} ({target})"
            if entry not in found:
                found.append(entry)
    return found


def script_problem(path_text: str) -> str | None:
    """Why ``path_text`` must not be run as SYSTEM, or None when it is fine."""
    path = Path(path_text)
    if not path.is_file():
        return f"{path} not found"
    try:
        writers = untrusted_writers(path)
    except Exception as exc:  # noqa: BLE001 - permission APIs failing: be safe
        return f"could not check the permissions of {path}: {exc}"
    if writers:
        return f"{path} can be changed by non-administrators: {', '.join(writers)}"
    return None
