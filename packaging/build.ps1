# Builds UPSGuard for Windows: the official embeddable Python plus UPSGuard's .py files, packed
# as dist\UPSGuard-<version>.zip with "Instalar - Install.cmd" (which runs "upsguard setup",
# see upsguard\installer.py).
#
# Why this layout: Smart App Control blocks unsigned programs that Microsoft does not know yet,
# and both a PyInstaller build and an Inno Setup installer are new unsigned programs at every
# release. Here the programs are python.exe / pythonw.exe from python.org, signed by the Python
# Software Foundation, renamed upsguard.exe and upsguardw.exe (renaming keeps the signature);
# UPSGuard itself is .py files, which Windows does not check, like the .jar files of a Java
# program.
#
# Output: dist\embedded\ (the program folder, also usable as is) and dist\UPSGuard-<version>.zip.
# Run from anywhere: .\packaging\build.ps1   (needs .venv with requirements-dev.txt)
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

# The same Python as the development environment (.venv), so compiled files and wheels match.
$pyVersion = "3.12.10"
$embedZip = "python-$pyVersion-embed-amd64.zip"
$embedSha256 = "4ACBED6DD1C744B0376E3B1CF57CE906F9DC9E95E68824584C8099A63025A3C3"
$packages = @("hidapi==0.16.0", "pywin32==312")

& .\.venv\Scripts\python -m pytest -q
if ($LASTEXITCODE -ne 0) { throw "tests failed" }

# 1. The embeddable Python, checked twice: the zip's hash and the signature of its programs.
$cache = Join-Path $root "build\embed"
New-Item -ItemType Directory -Force $cache | Out-Null
$zip = Join-Path $cache $embedZip
if (-not (Test-Path $zip)) {
    Invoke-WebRequest "https://www.python.org/ftp/python/$pyVersion/$embedZip" -OutFile $zip
}
if ((Get-FileHash $zip -Algorithm SHA256).Hash -ne $embedSha256) {
    Remove-Item $zip
    throw "$embedZip does not have the expected SHA-256"
}
$out = Join-Path $root "dist\embedded"
if (Test-Path $out) { Remove-Item -Recurse -Force $out }
Expand-Archive $zip $out
foreach ($exe in "python.exe", "pythonw.exe") {
    $sig = Get-AuthenticodeSignature (Join-Path $out $exe)
    if ($sig.Status -ne "Valid" -or $sig.SignerCertificate.Subject -notmatch "Python Software Foundation") {
        throw "$exe is not signed by the Python Software Foundation"
    }
}
Rename-Item (Join-Path $out "python.exe") "upsguard.exe"
Rename-Item (Join-Path $out "pythonw.exe") "upsguardw.exe"

# 2. Where Python looks for modules: the standard library, the program folder (upsguard,
#    tkinter) and site-packages; "import site" runs pywin32's .pth (it finds pywin32's DLLs).
Set-Content -Encoding ascii (Join-Path $out "python312._pth") @"
python312.zip
.
Lib\site-packages
import site
"@

# 3. Libraries, the same versions as .venv, from their official wheels.
& .\.venv\Scripts\python -m pip install --quiet --disable-pip-version-check --no-compile `
    --only-binary=:all: --target (Join-Path $out "Lib\site-packages") @packages
if ($LASTEXITCODE -ne 0) { throw "pip failed" }
$site = Join-Path $out "Lib\site-packages"
# pywin32 brings an editor, demos, tests, C headers and COM extras; UPSGuard uses win32\ (its
# .pyd files and lib\), pywin32_system32\ and win32com\client (Start menu shortcuts).
$unusedPywin32 = @(
    "pythonwin", "adodbapi", "isapi", "PyWin32.chm", "bin", "win32comext",
    "win32\Demos", "win32\test", "win32\include", "win32\libs", "win32\scripts",
    "win32com\demos", "win32com\HTML", "win32com\include", "win32com\libs", "win32com\makegw",
    "win32com\test", "win32com\servers"
)
foreach ($unused in $unusedPywin32) {
    $path = Join-Path $site $unused
    if (Test-Path $path) { Remove-Item -Recurse -Force $path }
}
# Parts of the embeddable Python that nothing in UPSGuard imports (database, installer files,
# sounds).
foreach ($unused in "sqlite3.dll", "_sqlite3.pyd", "_msi.pyd", "winsound.pyd") {
    Remove-Item -Force (Join-Path $out $unused) -ErrorAction SilentlyContinue
}

# 4. tkinter (the settings window): not part of the embeddable Python; taken from the full
#    Python of the same version, also signed by the Python Software Foundation.
$base = (& .\.venv\Scripts\python -c "import sys; print(sys.base_prefix)").Trim()
foreach ($dll in "_tkinter.pyd", "tcl86t.dll", "tk86t.dll", "zlib1.dll") {
    $src = Join-Path $base "DLLs\$dll"
    if (Test-Path $src) { Copy-Item $src $out }
}
Copy-Item -Recurse (Join-Path $base "Lib\tkinter") (Join-Path $out "tkinter")
New-Item -ItemType Directory -Force (Join-Path $out "tcl") | Out-Null
foreach ($dir in "tcl8.6", "tk8.6") {
    Copy-Item -Recurse (Join-Path $base "tcl\$dir") (Join-Path $out "tcl\$dir")
}
Get-ChildItem $out -Recurse -Directory -Filter "test*" | Where-Object { $_.FullName -match "\\tkinter\\test" } |
    Remove-Item -Recurse -Force
# Tcl/Tk extras the settings window does not use: time zones and date-format translations
# (UPSGuard's dates come from Python), Tk's demo programs and their images, two old packages.
foreach ($unused in "tcl8.6\tzdata", "tcl8.6\msgs", "tcl8.6\http1.0", "tcl8.6\opt0.4",
                    "tk8.6\demos", "tk8.6\images") {
    Remove-Item -Recurse -Force (Join-Path $out "tcl\$unused")
}

# 5. UPSGuard itself, as .py files, compiled ahead so nothing is written in Program Files later.
Copy-Item -Recurse (Join-Path $root "upsguard") (Join-Path $out "upsguard")
Get-ChildItem $out -Recurse -Directory -Filter "__pycache__" | Remove-Item -Recurse -Force
Copy-Item (Join-Path $root "LICENSE") $out
& .\.venv\Scripts\python -m compileall -q -j 0 (Join-Path $out "upsguard") (Join-Path $out "tkinter") $site
if ($LASTEXITCODE -ne 0) { throw "compileall failed" }

# 6. Smoke test of the folder: every module the program needs, then its version.
& (Join-Path $out "upsguard.exe") -c "import tkinter, win32api, win32service, win32serviceutil, servicemanager, win32com.client, hid, ssl, statistics, upsguard.tray, upsguard.settings_gui, upsguard.installer, upsguard.service; tkinter.Tcl().eval('info patchlevel')"
if ($LASTEXITCODE -ne 0) { throw "the embedded Python cannot load UPSGuard's modules" }
$version = (& (Join-Path $out "upsguard.exe") -m upsguard --version).Split(" ")[-1]
Write-Host "built upsguard $version (embedded Python $pyVersion)"

# 7. The zip: UPSGuard-<version>\UPSGuard\ (the program) and the .cmd that installs it.
$stage = Join-Path $root "build\zip\UPSGuard-$version"
if (Test-Path (Split-Path $stage)) { Remove-Item -Recurse -Force (Split-Path $stage) }
New-Item -ItemType Directory -Force $stage | Out-Null
Copy-Item -Recurse $out (Join-Path $stage "UPSGuard")
Set-Content -Encoding ascii (Join-Path $stage "Instalar - Install.cmd") @"
@echo off
rem UPSGuard: installs or upgrades it (Windows asks for administrator rights).
rem Instala ou atualiza o UPSGuard (o Windows pede permissao de administrador).
"%~dp0UPSGuard\upsguard.exe" -m upsguard setup
if errorlevel 1 pause
"@
$zipOut = Join-Path $root "dist\UPSGuard-$version.zip"
if (Test-Path $zipOut) { Remove-Item $zipOut }
# Python's zipfile: Windows PowerShell 5 (Compress-Archive, ZipFile) stores "\" in the names.
& .\.venv\Scripts\python -c "import shutil, sys; shutil.make_archive(sys.argv[1], 'zip', sys.argv[2], sys.argv[3])" `
    ($zipOut -replace '\.zip$', '') (Split-Path $stage) (Split-Path $stage -Leaf)
if ($LASTEXITCODE -ne 0) { throw "zip failed" }
Remove-Item -Recurse -Force (Split-Path $stage)
Get-Item $zipOut | Select-Object Name, Length
