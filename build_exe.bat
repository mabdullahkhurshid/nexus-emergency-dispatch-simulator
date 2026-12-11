@echo off
rem Build dist\NEXUS\NEXUS.exe with PyInstaller (one folder, no console window).
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo Run run_nexus.bat once first, or create .venv and install requirements-dev.txt
    exit /b 1
)
".venv\Scripts\python.exe" -m pip install -q -r requirements-dev.txt
".venv\Scripts\python.exe" -m PyInstaller --noconfirm --clean --windowed --name NEXUS ^
    --paths src ^
    --add-data "src\nexus\data;nexus\data" ^
    --collect-submodules nexus ^
    --exclude-module networkx --exclude-module pytest --exclude-module hypothesis ^
    --exclude-module tkinter --exclude-module matplotlib ^
    packaging\nexus_launcher.py
if errorlevel 1 exit /b 1
echo.
echo Built: dist\NEXUS\NEXUS.exe
