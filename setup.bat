@echo off
REM ============================================================
REM  Radiko Tool - Setup Script (Windows)
REM ============================================================

setlocal
cd /d "%~dp0"

echo === Radiko Tool Setup ===
echo.

REM --- Python ---
where python >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python not found. Install from https://python.org
    pause
    exit /b 1
)
for /f "tokens=*" %%v in ('python --version') do echo [OK] %%v

REM --- ffmpeg ---
where ffmpeg >nul 2>&1
if errorlevel 1 (
    echo [WARN] ffmpeg not found.
    echo Trying winget install ffmpeg...
    winget install --silent --accept-source-agreements --accept-package-agreements Gyan.FFmpeg
    where ffmpeg >nul 2>&1
    if errorlevel 1 (
        echo [ERROR] Vẫn không thấy ffmpeg. Cài thủ công:
        echo   1. Download from https://ffmpeg.org/download.html
        echo   2. Add bin\ folder to PATH
        pause
        exit /b 1
    )
)
echo [OK] ffmpeg found

REM --- venv ---
set VENV_DIR=.venv
if not exist "%VENV_DIR%" (
    echo.
    echo === Creating virtualenv: %VENV_DIR% ===
    python -m venv "%VENV_DIR%"
)

call "%VENV_DIR%\Scripts\activate.bat"
echo [OK] venv activated

REM --- Python packages ---
echo.
echo === Installing Python packages ===
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
if errorlevel 1 (
    echo [ERROR] pip install failed.
    pause
    exit /b 1
)

REM --- Directories ---
echo.
echo === Creating directories ===
if not exist channels mkdir channels
if not exist output mkdir output
if not exist temp mkdir temp
echo [OK] Directories created

echo.
echo === Setup complete! ===
echo.
echo Next steps:
echo   1. Run GUI:    run_gui.bat
echo   2. Or CLI:     .venv\Scripts\python.exe main.py --list-channels
echo   3. New chan:   .venv\Scripts\python.exe main.py --create-channel "My Show"
echo.
pause
