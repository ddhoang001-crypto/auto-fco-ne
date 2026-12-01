@echo off
setlocal
cd /d "%~dp0"
set "FC_ENV=%LOCALAPPDATA%\FCUpgrade\venv"
set "FC_PY=%FC_ENV%\Scripts\python.exe"

if exist "%FC_PY%" goto dependencies
where py.exe >nul 2>&1
if errorlevel 1 goto missing
py -3 -c "import sys, tkinter; sys.exit(sys.version_info < (3, 10))"
if errorlevel 1 goto missing
py -3 -m venv "%FC_ENV%"
if errorlevel 1 goto failed

:dependencies
"%FC_PY%" -c "from PIL import ImageGrab" >nul 2>&1
if not errorlevel 1 goto run
"%FC_PY%" -m pip install -r "%~dp0requirements.txt"
if errorlevel 1 goto failed

:run
"%FC_PY%" "%~dp0app.py"
if errorlevel 1 goto failed
exit /b 0

:missing
echo Install Python 3.10 or later from python.org with Tcl/Tk and the Python Launcher.
goto failed

:failed
echo Could not start FC Upgrade. See the error above.
pause
exit /b 1
