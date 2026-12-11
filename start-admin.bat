@echo off
setlocal EnableExtensions
cd /d "%~dp0"

title Codexing - Admin Panel Launcher

echo ==================================================
echo   Codexing Admin Panel Launcher
echo ==================================================
echo.

REM 1. Ensure Python virtual environment exists
if not exist ".venv\Scripts\python.exe" (
    echo [1/4] Creating Python virtual environment...
    python -m venv .venv
    if errorlevel 1 (
        echo ERROR: Python 3.12+ is required and must be on PATH.
        pause
        exit /b 1
    )
    echo [2/4] Installing Python dependencies...
    ".venv\Scripts\pip.exe" install -r requirements.txt
    if errorlevel 1 (
        echo ERROR: Failed to install dependencies from requirements.txt.
        pause
        exit /b 1
    )
) else (
    echo [1/4] Virtual environment found.
)

REM 2. Ensure .env exists
if not exist ".env" (
    if exist ".env.example" (
        echo [2/4] Creating .env from .env.example...
        copy /y ".env.example" ".env" >nul
    )
) else (
    echo [2/4] Environment configuration found.
)

set "FLASK_APP=run.py"

REM 3. Ensure database is migrated, seeded, and HOST user exists
if not exist "instance\codexing.db" (
    if exist "instance\codecrew.db" (
        echo [3/4] Migrating existing database to instance\codexing.db...
        copy /y "instance\codecrew.db" "instance\codexing.db" >nul
        ".venv\Scripts\flask.exe" db upgrade >nul 2>&1
        ".venv\Scripts\flask.exe" create-host >nul 2>&1
    ) else (
        echo [3/4] Initializing database and seeding initial data...
        ".venv\Scripts\flask.exe" db upgrade
        if errorlevel 1 (
            echo ERROR: Database migration failed.
            pause
            exit /b 1
        )
        ".venv\Scripts\flask.exe" seed
        if errorlevel 1 (
            echo ERROR: Database seeding failed.
            pause
            exit /b 1
        )
    )
) else (
    echo [3/4] Verifying database migrations and Host account...
    ".venv\Scripts\flask.exe" db upgrade >nul 2>&1
    ".venv\Scripts\flask.exe" create-host >nul 2>&1
)

echo.
echo   Admin Panel URL : http://127.0.0.1:5000/admin
echo   Host Login      : mp7553696@gmail.com (configured in .env)
echo.

REM 4. Check if server is already running on port 5000
netstat -ano | findstr /c:":5000 " | findstr /i "LISTENING" >nul 2>&1
if %errorlevel%==0 (
    echo [4/4] Codexing server is already running. Opening Admin Panel...
    start "" "http://127.0.0.1:5000/admin"
    timeout /t 3 /nobreak >nul
    exit /b 0
)

echo [4/4] Starting Codexing server and opening Admin Panel...
echo       Press Ctrl+C to stop the server.
echo.

start "" cmd /c "timeout /t 2 /nobreak >nul & start http://127.0.0.1:5000/admin"
".venv\Scripts\python.exe" run.py

if errorlevel 1 (
    echo.
    echo Server exited with an error.
    pause
)
endlocal
