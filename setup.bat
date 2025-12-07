@echo off
REM Setup script for Agent Runner (Windows)
REM This script creates a virtual environment and installs dependencies

echo ==========================================
echo Agent Runner Setup
echo ==========================================
echo.

REM Check if Python is installed
python --version >nul 2>&1
if errorlevel 1 (
    echo ERROR: Python is not installed. Please install Python 3.8 or higher.
    pause
    exit /b 1
)

REM Display Python version
echo Found:
python --version
echo.

REM Create virtual environment
if exist venv (
    echo Virtual environment already exists.
    set /p recreate="Do you want to recreate it? (y/N): "
    if /i "%recreate%"=="y" (
        echo Removing old virtual environment...
        rmdir /s /q venv
        echo Creating new virtual environment...
        python -m venv venv
    )
) else (
    echo Creating virtual environment...
    python -m venv venv
)

echo.
echo Activating virtual environment...
call venv\Scripts\activate.bat

echo Upgrading pip...
python -m pip install --upgrade pip

echo.
echo Installing dependencies from requirements.txt...
if exist requirements.txt (
    pip install -r requirements.txt
) else (
    echo No requirements.txt found (no external dependencies needed)
)

echo.
echo ==========================================
echo Setup Complete!
echo ==========================================
echo.
echo To use the Agent Runner:
echo   1. Activate the virtual environment:
echo      venv\Scripts\activate.bat
echo.
echo   2. Run the agent runner:
echo      python agent_runner.py
echo.
echo   3. When done, deactivate the environment:
echo      deactivate
echo.
pause
