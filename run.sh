#!/usr/bin/env bash
set -e

echo "========================================================"
echo "DIGITWIN: Emergency Infrastructure Decision Platform"
echo "Launching local FastAPI backend and Command Center..."
echo "========================================================"

if ! command -v python3 &> /dev/null; then
    echo "[ERROR] Python 3.10+ is required but not found in PATH."
    exit 1
fi

echo "Checking dependencies..."
pip3 install -r requirements.txt > /dev/null 2>&1 || true

echo "Starting DIGITWIN Platform..."
echo "Command Center: http://localhost:8000"
echo "Swagger API:    http://localhost:8000/docs"
python3 main.py
