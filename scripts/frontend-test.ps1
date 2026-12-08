$ErrorActionPreference = "Stop"

$frontend = (Resolve-Path (Join-Path $PSScriptRoot "..\frontend")).Path
Set-Location $frontend

npx vitest run --pool=threads
npx vue-tsc --build
npx vite build

Write-Host "Frontend checks passed."
