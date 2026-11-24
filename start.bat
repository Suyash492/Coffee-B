@echo off
REM Starts the Elysian Roasters backend (port 8001) and frontend (port 3000).
REM Each server runs in its own window; close a window to stop that server.

start "Backend - port 8001" /d "%~dp0backend" cmd /k ".venv\Scripts\python -m uvicorn server:app --host 0.0.0.0 --port 8001 --reload"
start "Frontend - port 3000" /d "%~dp0frontend" cmd /k "yarn start"

echo Backend and frontend are starting in separate windows.
echo The browser opens at http://localhost:3000 once the frontend finishes compiling.
