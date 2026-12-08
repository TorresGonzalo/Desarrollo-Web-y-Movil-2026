
param(
    [switch]$PurgeVolumes
)

$ErrorActionPreference = "Stop"
$RootDir = Split-Path -Parent $PSScriptRoot
Set-Location $RootDir

if ($PurgeVolumes) {
    docker compose down -v
    Write-Host "[Happy Kids] Contenedores y volúmenes detenidos y eliminados." -ForegroundColor Yellow
} else {
    docker compose down
    Write-Host "[Happy Kids] Contenedores detenidos (volúmenes conservados)." -ForegroundColor Green
}
