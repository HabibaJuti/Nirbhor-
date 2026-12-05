# Nirbhor - PowerShell start script. If blocked: Set-ExecutionPolicy -Scope Process Bypass
Set-Location $PSScriptRoot
if (-not (Test-Path venv)) { python -m venv venv }
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
Write-Host "Open http://localhost:5000"
python run.py
