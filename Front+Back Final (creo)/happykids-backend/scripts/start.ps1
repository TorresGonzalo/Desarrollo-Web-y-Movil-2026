$ErrorActionPreference = "Stop"
$RootDir = Split-Path -Parent $PSScriptRoot
Set-Location $RootDir

if (-not (Test-Path ".env")) {
    throw "Falta .env. Ejecuta primero .\scripts\setup.ps1"
}

Write-Host "[Happy Kids] Construyendo e iniciando infraestructura (Hito 1)..." -ForegroundColor Cyan

$prevPref = $ErrorActionPreference
$ErrorActionPreference = "Continue"
docker compose up -d --build
$upExit = $LASTEXITCODE
$ErrorActionPreference = $prevPref

Write-Host "`n[Happy Kids] Estado de los contenedores:" -ForegroundColor Cyan
docker compose ps -a

if ($upExit -ne 0) {
    Write-Host "`n[ERROR] docker compose up falló (código $upExit). Mostrando logs de diagnóstico:" -ForegroundColor Red
    docker compose logs --tail=80 mongo vault mongo-init vault-init
    exit $upExit
}

$mongoInitCode = ((docker compose ps -a --format json mongo-init | ConvertFrom-Json) | Select-Object -First 1).ExitCode
$vaultInitCode = ((docker compose ps -a --format json vault-init | ConvertFrom-Json) | Select-Object -First 1).ExitCode

Write-Host "`n[Happy Kids] Logs de inicialización (mongo-init y vault-init):" -ForegroundColor Cyan
docker compose logs mongo-init vault-init

if ($mongoInitCode -ne 0 -or $vaultInitCode -ne 0) {
    Write-Host "`n[ERROR] Falló la inicialización (mongo-init=$mongoInitCode, vault-init=$vaultInitCode). Logs de mongo y vault:" -ForegroundColor Red
    docker compose logs --tail=80 mongo vault
    exit 1
}

Write-Host "`n[Happy Kids] Infraestructura Hito 1 iniciada y lista." -ForegroundColor Green