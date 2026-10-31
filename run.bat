@echo off
title DIGITWIN: Emergency Infrastructure Decision Platform
echo ========================================================
echo DIGITWIN: Emergency Infrastructure Decision Platform
echo Launching local FastAPI backend and Command Center...
echo ========================================================

python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERROR] Python 3.10+ is required but not found in PATH.
    echo Please install Python from https://www.python.org/ or use the static Netlify build.
    pause
    exit /b 1
)

echo Checking dependencies...
pip install -r requirements.txt >nul 2>&1

echo Starting DIGITWIN Platform...
echo Command Center: http://localhost:8000
echo Swagger API:    http://localhost:8000/docs
python main.py
pause
