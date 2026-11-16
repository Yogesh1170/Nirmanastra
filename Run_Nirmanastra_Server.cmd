@echo off
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" exit /b 2

".venv\Scripts\python.exe" -m streamlit run app.py ^
  --server.headless true ^
  --server.port 8501 ^
  --server.address 127.0.0.1 ^
  --browser.gatherUsageStats false ^
  >> "reports\dashboard_server.log" 2>> "reports\dashboard_server_stderr.log"
