@echo off
rem Run NEXUS from source. First run creates a virtual environment and installs packages.
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo Creating virtual environment...
    py -3 -m venv .venv || python -m venv .venv
    if errorlevel 1 (
        echo Python 3.12 or newer is required: https://www.python.org/downloads/
        pause
        exit /b 1
    )
    ".venv\Scripts\python.exe" -m pip install --upgrade pip
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt
)
set "PYTHONPATH=%~dp0src"
".venv\Scripts\python.exe" -m nexus %*
if errorlevel 1 pause
