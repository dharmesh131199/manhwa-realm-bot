@echo off
cd /d "%~dp0"
set "PYTHON_EXE=C:\Users\Qtonz\AppData\Local\Programs\Python\Python312\python.exe"
if not exist "%PYTHON_EXE%" set "PYTHON_EXE=python"

echo [Reel-to-Shorts] Starting automation check...
"%PYTHON_EXE%" main.py
echo [Reel-to-Shorts] Finished execution at %date% %time%
pause
