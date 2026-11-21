@echo off
REM Builds dist\MIMAN_AI\MIMAN_AI.exe (portable folder: copy it to another Windows PC).
REM AI model weights are NOT bundled: they are downloaded by Ollama on each PC (licences stay with their owners).
cd /d "%~dp0"
call .venv\Scripts\activate.bat || (echo Run install.bat first & pause & exit /b 1)
python -m pip install pyinstaller
pyinstaller --noconfirm miman_ai.spec || (echo Build failed & pause & exit /b 1)
echo.
echo Built: dist\MIMAN_AI\MIMAN_AI.exe
pause
