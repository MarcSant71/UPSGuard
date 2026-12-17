# Builds dist\upsguard\ (upsguard.exe, upsguardw.exe + _internal\) with PyInstaller.
# Run from anywhere: .\packaging\build.ps1
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
& .\.venv\Scripts\python -m pytest -q
if ($LASTEXITCODE -ne 0) { throw "tests failed" }
& .\.venv\Scripts\pyinstaller --noconfirm --clean --distpath dist --workpath build packaging\upsguard.spec
if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed" }
& .\dist\upsguard\upsguard.exe --version
