$ErrorActionPreference = "Stop"

$backend = (Resolve-Path (Join-Path $PSScriptRoot "..\backend")).Path
Set-Location $backend

& ".\.venv\Scripts\python.exe" manage.py runserver 127.0.0.1:8000
