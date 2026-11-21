@echo off
REM MIMAN AI - installation (Windows 11). Everything is free. Run once.
setlocal
cd /d "%~dp0"
echo.
echo === MIMAN AI installation ===
where python >nul 2>nul
if errorlevel 1 (
  echo Python is not installed. Install Python 3.12 from https://www.python.org/downloads/windows/
  echo ^(tick "Add python.exe to PATH"^), then run install.bat again.
  pause & exit /b 1
)
if not exist .venv (
  echo Creating the virtual environment...
  python -m venv .venv || (echo Could not create .venv & pause & exit /b 1)
)
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
python -m pip install -r requirements.txt || (echo Package installation failed & pause & exit /b 1)
echo.
where ollama >nul 2>nul
if errorlevel 1 (
  echo Ollama ^(free local AI engine^) is not installed.
  echo Download it from https://ollama.com/download/windows , install it, then run install.bat again
  echo to download the AI models. MIMAN AI also works without it for direct commands.
) else (
  echo Downloading the recommended local models for an 8 GB GPU ^(about 10 GB, once^)...
  ollama pull qwen2.5:7b-instruct-q4_K_M
  ollama pull qwen2.5vl:7b
)
echo.
echo Checking this computer...
python run_miman.py doctor
echo.
echo Installation finished. Start MIMAN AI with run_miman.bat
pause
