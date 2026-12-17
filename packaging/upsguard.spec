# PyInstaller spec: one folder, two programs sharing the same files.
#   upsguard.exe   console: command line and the Windows service
#   upsguardw.exe  no console: settings window (and, later, the tray icon)
# Build with packaging\build.ps1.
import os

ROOT = os.path.abspath(os.path.join(SPECPATH, ".."))
ENTRY = os.path.join(ROOT, "packaging", "entry.py")
ICON = os.path.join(ROOT, "upsguard", "assets", "online.ico")


def analysis():
    return Analysis(
        [ENTRY],
        pathex=[ROOT],
        hiddenimports=["win32timezone", "upsguard.tray"],
        datas=[(os.path.join(ROOT, "upsguard", "assets", "*.ico"), "upsguard/assets")],
        excludes=["pytest", "setuptools", "pkg_resources", "distutils"],
    )


cli = analysis()
gui = analysis()
cli_exe = EXE(
    PYZ(cli.pure), cli.scripts, [], exclude_binaries=True, name="upsguard", console=True, upx=False, icon=ICON
)
gui_exe = EXE(
    PYZ(gui.pure), gui.scripts, [], exclude_binaries=True, name="upsguardw", console=False, upx=False, icon=ICON
)
COLLECT(cli_exe, gui_exe, cli.binaries, cli.datas, gui.binaries, gui.datas, name="upsguard", upx=False)
