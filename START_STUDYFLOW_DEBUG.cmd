@echo off
REM Keeps a Command Prompt open even if the startup script exits.
cd /d "%~dp0"
cmd /d /k run_windows.bat
