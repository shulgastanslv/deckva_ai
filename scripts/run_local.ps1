# Запуск API локально: активация .venv + uvicorn
$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $PSScriptRoot
$AppDir = Join-Path $Root "app"
$Activate = Join-Path $Root ".venv\Scripts\Activate.ps1"

if (-not (Test-Path $Activate)) {
    Write-Error "Не найден $Activate. Создай venv: python -m venv .venv"
}
if (-not (Test-Path (Join-Path $AppDir "main.py"))) {
    Write-Error "Не найден app\main.py"
}

Set-Location $AppDir
. $Activate

$hostAddr = if ($env:HOST) { $env:HOST } else { "127.0.0.1" }
$port = if ($env:PORT) { $env:PORT } else { "8000" }

Write-Host "uvicorn http://${hostAddr}:${port}  (ctrl+c — стоп)"
uvicorn main:app --host $hostAddr --port $port --reload
