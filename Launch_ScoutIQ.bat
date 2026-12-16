@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Run Setup.bat first.
  pause
  exit /b 1
)
set "SCOUTIQ_WORKSPACE_DB=%CD%\data\processed\scoutiq_workspace.sqlite"
set "STREAMLIT_BROWSER_GATHER_USAGE_STATS=false"
".venv\Scripts\python.exe" -m streamlit run streamlit_app_v4.py --server.address 127.0.0.1 --browser.gatherUsageStats false
if errorlevel 1 (
  echo ScoutIQ could not start. Review the error above.
  pause
  exit /b 1
)
