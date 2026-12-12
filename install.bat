@echo off
setlocal
cd /d "%~dp0"

set "PY="
where py >nul 2>nul
if not errorlevel 1 set "PY=py -3"
if not defined PY (
    where python >nul 2>nul
    if not errorlevel 1 set "PY=python"
)

if not defined PY (
    echo.
    echo Python was not found on this computer.
    echo Install Python 3.10 or newer from https://www.python.org/downloads/
    echo and tick "Add python.exe to PATH" during setup.
    echo.
    pause
    exit /b 1
)

%PY% -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)"
if errorlevel 1 (
    echo.
    echo Python 3.10 or newer is required.
    echo Install it from https://www.python.org/downloads/
    echo.
    pause
    exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
    echo Creating a virtual environment in .venv ...
    %PY% -m venv .venv
    if errorlevel 1 goto failed
)

echo Installing the required packages ...
".venv\Scripts\python.exe" -m pip install --upgrade pip
if errorlevel 1 goto failed
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto failed

echo.
echo Installation complete.
echo.
echo   Start the desktop app:   Run GUI.bat
echo   Use the command line:    .venv\Scripts\python.exe extract.py ^<url^>
echo.
pause
exit /b 0

:failed
echo.
echo Installation failed. Read the messages above, then try again.
echo.
pause
exit /b 1
