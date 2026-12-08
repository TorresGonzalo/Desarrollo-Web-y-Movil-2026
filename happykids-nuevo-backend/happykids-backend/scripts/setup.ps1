
param(
    [switch]$Reset
)

$ErrorActionPreference = "Stop"
$RootDir = Split-Path -Parent $PSScriptRoot
Set-Location $RootDir

$pythonCmd = Get-Command python -ErrorAction SilentlyContinue
if (-not $pythonCmd) {
    throw "No se encontró 'python' en el PATH. Instala Python 3.10+."
}

$dockerCmd = Get-Command docker -ErrorAction SilentlyContinue
if (-not $dockerCmd) {
    throw "No se encontró 'docker' en el PATH. Inicia Docker Desktop."
}

if ($Reset) {
    python scripts/setup.py --reset
} else {
    python scripts/setup.py
}

Write-Host "`n[Happy Kids] Setup completado. Ahora ejecuta: .\scripts\start.ps1" -ForegroundColor Green
