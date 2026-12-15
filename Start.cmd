@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  py -3.12 -m venv .venv || goto failed
)
call .venv\Scripts\activate.bat
python -m pip install -r requirements.txt || goto failed
python -m streamlit run app.py --server.address=127.0.0.1 --server.port=8503 --browser.gatherUsageStats=false
exit /b
:failed
echo Setup failed. Check the prerequisites in README.md.
pause
exit /b 1
