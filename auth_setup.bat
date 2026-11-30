@echo off
cd /d "%~dp0"
set "PYTHON_EXE=C:\Users\Qtonz\AppData\Local\Programs\Python\Python312\python.exe"
if not exist "%PYTHON_EXE%" set "PYTHON_EXE=python"

echo =======================================================
echo   YouTube Channel OAuth Authorization Setup
echo =======================================================
"%PYTHON_EXE%" auth_setup.py
pause
