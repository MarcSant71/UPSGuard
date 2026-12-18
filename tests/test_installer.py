"""The zip installer's registry values and shortcuts (no system changes in tests)."""

from pathlib import Path

from upsguard import installer
from upsguard.i18n import set_language

APP = Path(r"C:\Program Files\UPSGuard")


def test_tray_starts_through_the_signed_python() -> None:
    assert installer.tray_command(APP) == r'"C:\Program Files\UPSGuard\upsguardw.exe" -m upsguard tray'


def test_entry_in_settings_apps() -> None:
    values = installer.uninstall_values(APP, 43_000)
    assert values["UninstallString"] == r'"C:\Program Files\UPSGuard\upsguardw.exe" -m upsguard uninstall'
    assert values["DisplayIcon"] == r"C:\Program Files\UPSGuard\upsguard\assets\online.ico"
    assert values["DisplayVersion"] == installer.__version__
    assert values["EstimatedSize"] == 43_000 and values["NoModify"] == 1


def test_shortcuts_follow_the_language() -> None:
    set_language("pt")
    try:
        names = [name for name, _target, _args in installer.shortcuts(APP)]
        assert names == [
            "UPSGuard - Configurações", "UPSGuard - Ícone de status",
            "UPSGuard - Log e histórico", "UPSGuard - Scripts", "Desinstalar o UPSGuard",
        ]  # fmt: skip
    finally:
        set_language("en")
    commands = {name: args for name, _target, args in installer.shortcuts(APP)}
    assert commands["UPSGuard - Settings"] == "-m upsguard settings"
    assert commands["Uninstall UPSGuard"] == "-m upsguard uninstall"


def test_old_installer_leftovers_are_known() -> None:
    assert "_internal" in installer.OLD_LAYOUT  # PyInstaller's folder of 0.1.x
    assert installer.INNO_UNINSTALL_KEY.endswith("{8D3B6E2A-4C1F-4E8B-9A7D-5F2C1B0E6A93}_is1")
