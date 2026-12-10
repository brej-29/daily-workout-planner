# Run Kinetic from source on Windows in its own window
$ErrorActionPreference = "Stop"
if (-not (Test-Path .venv)) { python -m venv .venv; .\.venv\Scripts\pip install -r requirements.txt -r requirements-desktop.txt }
.\.venv\Scripts\python launcher.py
