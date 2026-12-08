$ErrorActionPreference = "Stop"

$backend = (Resolve-Path (Join-Path $PSScriptRoot "..\backend")).Path
Set-Location $backend

$python = ".\.venv\Scripts\python.exe"

& $python manage.py check
& $python manage.py makemigrations --check --dry-run
& $python -m ruff check mainapp config
& $python manage.py test

Write-Host "Backend checks passed."
