@echo off
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo Run install.bat first to create the environment.
    pause
    exit /b 1
)

echo Installing the build tools ...
".venv\Scripts\python.exe" -m pip install -r requirements-build.txt
if errorlevel 1 goto failed

".venv\Scripts\python.exe" build_exe.py
if errorlevel 1 goto failed

echo.
echo The standalone app is in the dist folder:
echo   dist\YouTube Transcript Extractor.exe
echo.
pause
exit /b 0

:failed
echo.
echo The build failed. Read the messages above, then try again.
echo.
pause
exit /b 1
