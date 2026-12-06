@echo off
setlocal
set "PY=%USERPROFILE%\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe"
if not exist "%PY%" set "PY=python"
set "OUT=%~dp0..\..\probes\nes-cart1151\inventory"
set "DB=C:\works\emucap\adapters\mesen2\work\mesen\UI\Dependencies\MesenNesDB.txt"
if exist "%DB%" (
  "%PY%" -B "%~dp0nes_compat.py" --db "%DB%" --out "%OUT%" %*
) else (
  "%PY%" -B "%~dp0nes_compat.py" --out "%OUT%" %*
)
if errorlevel 1 (
  pause
  exit /b 1
)
if not defined NES_SCAN_NO_OPEN start "" "%OUT%\compat.html"
