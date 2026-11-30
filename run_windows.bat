@echo off
setlocal EnableExtensions DisableDelayedExpansion
title StudyFlow AI - Windows Startup

REM Always run from the project directory, even if the folder is renamed.
cd /d "%~dp0"
if errorlevel 1 goto bad_folder

set "LOG=%CD%\studyflow_startup.log"
>"%LOG%" echo StudyFlow startup %DATE% %TIME%
>>"%LOG%" echo Working directory: "%CD%"

echo ===================================================
echo StudyFlow AI - Screen 1 Dashboard - Windows startup
echo ===================================================
echo Project folder: "%CD%"
echo Startup log: %LOG%
echo.

if not exist "backend\main.py" goto bad_folder
if not exist "frontend\package.json" goto bad_folder
if not exist "requirements.txt" goto bad_folder

where npm >nul 2>&1
if errorlevel 1 goto missing_npm

echo [1/5] Checking Python environment...
if exist ".venv\Scripts\python.exe" goto venv_ready

echo Creating a fresh local Python virtual environment.
py -3.13 -m venv .venv >>"%LOG%" 2>&1
if exist ".venv\Scripts\python.exe" goto venv_ready
py -3.12 -m venv .venv >>"%LOG%" 2>&1
if exist ".venv\Scripts\python.exe" goto venv_ready
py -3 -m venv .venv >>"%LOG%" 2>&1
if exist ".venv\Scripts\python.exe" goto venv_ready
python -m venv .venv >>"%LOG%" 2>&1
if not exist ".venv\Scripts\python.exe" goto missing_python

:venv_ready
set "PY=%CD%\.venv\Scripts\python.exe"
"%PY%" --version
if errorlevel 1 goto missing_python

echo [2/5] Checking for older StudyFlow servers...
"%PY%" -c "import socket,sys; ports=[8000,5173]; busy=[p for p in ports if socket.socket().connect_ex(('127.0.0.1',p))==0]; print('Ports occupied: '+str(busy) if busy else 'Ports available'); sys.exit(1 if busy else 0)"
if errorlevel 1 goto ports_busy

echo [3/5] Protecting previous saved records...
"%PY%" -m backend.backup_db >>"%LOG%" 2>&1
if errorlevel 1 goto backup_failed

echo Checking free Python dependencies...
"%PY%" -c "import fastapi, uvicorn, sklearn, pandas, fitz, pptx, docx, multipart, pytest" >nul 2>&1
if not errorlevel 1 goto python_ready

echo Installing Python dependencies - first run needs internet.
"%PY%" -m pip install -r requirements.txt >>"%LOG%" 2>&1
if errorlevel 1 goto pip_failed

:python_ready
echo [4/5] Checking React and Vite dependencies...
if exist "frontend\node_modules\vite\bin\vite.js" goto frontend_ready

echo Installing frontend dependencies - first run needs internet.
pushd "frontend"
call npm install --no-audit --no-fund >>"%LOG%" 2>&1
if errorlevel 1 goto npm_failed_from_frontend
popd

:frontend_ready
echo [5/5] Starting both local servers...
echo.
start "StudyFlow AI Backend" /D "%CD%" "%ComSpec%" /k ".venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000"
if errorlevel 1 goto start_failed
start "StudyFlow AI Frontend" /D "%CD%\frontend" "%ComSpec%" /k "npm run dev"
if errorlevel 1 goto start_failed

echo.
echo The Backend and Frontend windows should stay open.
echo Waiting briefly before opening the browser...
timeout /t 6 /nobreak >nul 2>&1
start "" "http://127.0.0.1:5173"
echo.
echo Browser: http://127.0.0.1:5173
echo API health: http://127.0.0.1:8000/api/health
echo If a server reports an error, check its window.
echo If this setup reports an error, see: %LOG%
echo.
pause
exit /b 0

:npm_failed_from_frontend
popd
goto npm_failed

:bad_folder
echo ERROR: This batch file must be in the extracted StudyFlow root folder.
echo Make sure backend, frontend, and requirements.txt are next to it.
goto failed

:missing_npm
echo ERROR: npm was not found. Install Node.js 22 and open a new Command Prompt.
goto failed

:missing_python
echo ERROR: A usable Python environment could not be created.
echo Install Python 3.13 with the Windows Python launcher enabled.
goto failed

:ports_busy
echo ERROR: Port 8000 or 5173 is already in use.
echo Close the earlier StudyFlow Backend and Frontend windows first.
goto failed

:backup_failed
echo ERROR: The existing SQLite database could not be backed up.
echo Startup stopped to protect your saved work.
goto failed

:pip_failed
echo ERROR: Python dependency installation failed.
echo Check your internet connection and startup log.
goto failed

:npm_failed
echo ERROR: React and Vite dependency installation failed.
echo Check your internet connection and startup log.
goto failed

:start_failed
echo ERROR: Failed to start a server window.
goto failed

:failed
echo.
echo ===== Start failure information =====
echo Project: "%CD%"
if defined LOG echo Log file: %LOG%
if defined LOG if exist "%LOG%" type "%LOG%"
echo ====================================
echo Copy the error above or send the startup log if you need help.
pause
exit /b 1
