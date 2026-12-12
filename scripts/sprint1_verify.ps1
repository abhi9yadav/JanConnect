# Local verification script for JanConnect Sprint 1
$ErrorActionPreference = "Stop"

$Py = "..\.venv\Scripts\python.exe"
$env:DATABASE_URL = "sqlite:///./janconnect_dev.db"

Write-Host "1. Running Alembic migrations..."
& $Py -m alembic -c backend/alembic.ini upgrade head

Write-Host "2. Validating Prayagraj district config..."
& $Py -m jandata.cli district validate --config configs/districts/prayagraj.yaml

Write-Host "3. Onboarding Prayagraj geography & source registry..."
& $Py -m jandata.cli district onboard --config configs/districts/prayagraj.yaml --live-portal

Write-Host "4. Running automated tests..."
& $Py -m pytest -v
