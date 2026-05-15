@echo off
REM Launch Radiko Tool GUI (Windows)

setlocal
cd /d "%~dp0"

if exist ".venv\Scripts\activate.bat" (
    call ".venv\Scripts\activate.bat"
)

python gui.py %*
