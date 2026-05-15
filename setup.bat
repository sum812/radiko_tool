@echo off
REM ============================================================
REM  Radiko Tool - Setup Script (Windows)
REM ============================================================

chcp 65001 >nul 2>&1
setlocal
cd /d "%~dp0"

echo === Radiko Tool Setup ===
echo.

REM --- Python ---
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python not found. Install from https://www.python.org/downloads/
    echo         Make sure to tick "Add Python to PATH" during installation.
    pause
    exit /b 1
)
for /f "tokens=*" %%v in ('python --version 2^>^&1') do echo [OK] %%v

REM --- ffmpeg ---
ffmpeg -version >nul 2>&1
if errorlevel 1 (
    echo [WARN] ffmpeg not found. Trying to install automatically...
    echo.
    call :try_install_ffmpeg
    ffmpeg -version >nul 2>&1
    if errorlevel 1 (
        echo [ERROR] ffmpeg still not found. Please install manually:
        echo   1. Download: https://www.gyan.dev/ffmpeg/builds/ (ffmpeg-release-essentials.zip^)
        echo   2. Extract and copy ffmpeg.exe to C:\Windows\System32\
        echo      OR add the bin\ folder to your PATH, then restart terminal
        echo   3. Re-run this setup script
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
goto :eof

:try_install_ffmpeg
where winget >nul 2>&1
if not errorlevel 1 (
    echo [INFO] Installing ffmpeg via winget...
    winget install --silent --accept-source-agreements --accept-package-agreements Gyan.FFmpeg
    exit /b 0
)
where choco >nul 2>&1
if not errorlevel 1 (
    echo [INFO] Installing ffmpeg via chocolatey...
    choco install ffmpeg -y
    exit /b 0
)
where scoop >nul 2>&1
if not errorlevel 1 (
    echo [INFO] Installing ffmpeg via scoop...
    scoop install ffmpeg
    exit /b 0
)
exit /b 1
