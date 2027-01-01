@echo off
setlocal
cd /d "%~dp0"
if not exist "frontend\account.bundle.js" (
    echo Please extract the complete CropCure ZIP into one folder before starting.
    goto failed
)
set "PY=.venv\Scripts\python.exe"
if not exist "%PY%" (
    where py.exe >nul 2>nul
    if errorlevel 1 (
        python -m venv .venv
    ) else (
        py -3 -m venv .venv
    )
)
if not exist "%PY%" (
    echo Install Python 3.12 for Windows from https://www.python.org/downloads/ and try again.
    goto failed
)
"%PY%" -c "from backend.app import app" >nul 2>nul
if errorlevel 1 (
    echo Installing the Python packages for the web app and sign-in...
    "%PY%" -m pip install -r requirements-web.txt
    if errorlevel 1 goto failed
)
echo Keep this window open while using CropCure. Stop any older copy on port 5000.
"%PY%" app.py --open-browser
if errorlevel 1 goto failed
exit /b 0

:failed
echo CropCure could not start. Check the message above.
pause
exit /b 1
