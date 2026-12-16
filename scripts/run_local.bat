@echo off
setlocal
cd /d "%~dp0.."

if not exist ".venv\Scripts\activate.bat" (
  echo Не найден .venv\Scripts\activate.bat. Создай venv: python -m venv .venv
  exit /b 1
)
if not exist "app\main.py" (
  echo Не найден app\main.py
  exit /b 1
)

call ".venv\Scripts\activate.bat"
cd /d "%~dp0..\app"

if "%HOST%"=="" set HOST=127.0.0.1
if "%PORT%"=="" set PORT=8000

echo uvicorn http://%HOST%:%PORT%  (ctrl+c — стоп)
uvicorn main:app --host %HOST% --port %PORT% --reload
