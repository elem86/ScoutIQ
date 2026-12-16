@echo off
setlocal
cd /d "%~dp0"
echo ScoutIQ - first-time setup (Windows, Python 3.14)
if exist ".venv\Scripts\python.exe" goto checkvenv
where py >nul 2>&1
if errorlevel 1 goto fallback
py -3.14 -c "import sys; assert sys.version_info[:2]==(3,14)" >nul 2>&1
if errorlevel 1 goto fallback
py -3.14 -m venv .venv
if errorlevel 1 goto failed
goto checkvenv
:fallback
python -c "import sys; assert sys.version_info[:2]==(3,14)" >nul 2>&1
if errorlevel 1 (
  echo Python 3.14 is required. Install 64-bit Python 3.14 from python.org, then rerun Setup.bat.
  goto failed
)
python -m venv .venv
if errorlevel 1 goto failed
:checkvenv
".venv\Scripts\python.exe" -c "import sys; assert sys.version_info[:2]==(3,14)"
if errorlevel 1 goto failed
".venv\Scripts\python.exe" -m pip install -r requirements-runtime.txt
if errorlevel 1 goto failed
".venv\Scripts\python.exe" -m pip check
if errorlevel 1 goto failed
".venv\Scripts\python.exe" scripts\check_release_runtime.py
if errorlevel 1 goto failed
echo Setup complete. Double-click Launch_ScoutIQ.bat.
pause
exit /b 0
:failed
echo Setup failed. Review the error above. No database reset was performed.
pause
exit /b 1
