@echo off
chcp 65001 >nul
cd /d "%~dp0"

where python >nul 2>nul
if errorlevel 1 (
  echo [ClearGaze] Python 3.10+ was not found in PATH.
  echo Install Python, tick "Add python.exe to PATH", then run:
  echo     python -m pip install -r requirements.txt
  pause
  exit /b 1
)

where pythonw >nul 2>nul
if not errorlevel 1 (
  start "" pythonw main.py %*
  exit /b 0
)

python main.py %*
if errorlevel 1 pause
