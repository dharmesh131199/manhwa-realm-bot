@echo off
cd /d "%~dp0"
echo ========================================================
echo   GitHub Repository Secrets for 24/7 Cloud Automation
echo ========================================================
echo.
echo [1] Secret Name: CLIENT_SECRET_JSON
echo --------------------------------------------------------
type client_secret.json
echo.
echo.
echo --------------------------------------------------------
echo [2] Secret Name: TOKEN_JSON
echo --------------------------------------------------------
type token.json
echo.
echo.
echo ========================================================
pause
