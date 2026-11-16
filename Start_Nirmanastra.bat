@echo off
setlocal
cd /d "%~dp0"

if exist ".venv\Scripts\pythonw.exe" (
    ".venv\Scripts\python.exe" -c "import sys; raise SystemExit(0 if sys.executable else 1)" >nul 2>&1
    if not errorlevel 1 (
        start "" ".venv\Scripts\pythonw.exe" "%~dp0launcher.pyw"
        exit /b 0
    )
    echo Existing .venv is stale; falling back to the installed Python launcher.
)

where pyw >nul 2>&1
if %errorlevel% equ 0 (
    start "" pyw -3 "%~dp0launcher.pyw"
    exit /b 0
)

where pythonw >nul 2>&1
if %errorlevel% equ 0 (
    start "" pythonw "%~dp0launcher.pyw"
    exit /b 0
)

echo Python with Tkinter was not found. Install Python, then follow README.md.
pause
