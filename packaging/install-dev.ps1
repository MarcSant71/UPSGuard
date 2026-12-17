# Installs the build in dist\upsguard as the UPSGuard service, the way the installer will:
# files in C:\Program Files\UPSGuard (only administrators can change them), data and config in
# C:\ProgramData\UPSGuard. Run in an administrator PowerShell, after build.ps1.
#   .\packaging\install-dev.ps1 [-ConfigFrom path\to\config.toml]
param([string]$ConfigFrom = "")
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$target = Join-Path $env:ProgramFiles "UPSGuard"
if (Get-Service UPSGuard -ErrorAction SilentlyContinue) {
    Stop-Service UPSGuard   # its exe must not be in use while it is replaced
}
robocopy (Join-Path $root "dist\upsguard") $target /MIR /NFL /NDL /NJH /NJS /NP | Out-Null
if ($LASTEXITCODE -ge 8) { throw "copy failed (robocopy $LASTEXITCODE)" }
$exe = Join-Path $target "upsguard.exe"
$installArgs = @("service", "install")
if ($ConfigFrom) { $installArgs += @("--config-from", (Resolve-Path $ConfigFrom).Path) }
& $exe @installArgs
if ($LASTEXITCODE -ne 0) { throw "service install failed" }
& $exe service status
