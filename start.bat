@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  py -3.12 -m venv .venv
  if errorlevel 1 goto failed
)
".venv\Scripts\python.exe" -m pip check >nul 2>&1
if errorlevel 1 goto install
".venv\Scripts\python.exe" -c "import fastapi, uvicorn, sqlalchemy, alembic, jwt, aiosqlite, swagger_ui, httpx, pytest" >nul 2>&1
if not errorlevel 1 goto run
:install
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto failed
:run
".venv\Scripts\python.exe" run.py
if errorlevel 1 goto failed
exit /b 0
:failed
echo Check Python 3.12, the Python launcher and the internet connection for setup.
pause
exit /b 1
