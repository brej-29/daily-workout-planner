# Build Kinetic.exe on Windows (PowerShell, Python 3.10+ on PATH)
$ErrorActionPreference = "Stop"
python -m venv .venv
.\.venv\Scripts\pip install -r requirements.txt -r requirements-desktop.txt
.\.venv\Scripts\pyinstaller kinetic.spec --noconfirm
Write-Host "`nDone: dist\Kinetic\Kinetic.exe" -ForegroundColor Green
