# Builds dist\upsguard\ (upsguard.exe, upsguardw.exe + _internal\) with PyInstaller, then the
# installer dist\UPSGuard-Setup-<version>.exe with Inno Setup 6 (skipped if it is not installed).
# Run from anywhere: .\packaging\build.ps1
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
& .\.venv\Scripts\python -m pytest -q
if ($LASTEXITCODE -ne 0) { throw "tests failed" }
& .\.venv\Scripts\pyinstaller --noconfirm --clean --distpath dist --workpath build packaging\upsguard.spec
if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed" }
$version = (& .\dist\upsguard\upsguard.exe --version).Split(" ")[-1]
Write-Host "built upsguard $version"

$iscc = @(
    "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe",
    "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
    "$env:ProgramFiles\Inno Setup 6\ISCC.exe"
) | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $iscc) {
    Write-Warning "Inno Setup 6 not found: installer not built (winget install --id JRSoftware.InnoSetup --exact)"
    return
}
& $iscc /Q "/DAppVersion=$version" packaging\upsguard.iss
if ($LASTEXITCODE -ne 0) { throw "Inno Setup failed" }
Get-Item "dist\UPSGuard-Setup-$version.exe" | Select-Object Name, Length
