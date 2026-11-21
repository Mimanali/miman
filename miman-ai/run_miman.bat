@echo off
cd /d "%~dp0"
if exist .venv\Scripts\pythonw.exe (
  start "" .venv\Scripts\pythonw.exe run_miman.py
) else (
  echo Run install.bat first.
  pause
)
