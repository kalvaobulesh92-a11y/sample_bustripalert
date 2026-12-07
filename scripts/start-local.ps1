$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

if (-not (Test-Path ".env")) {
    Copy-Item ".env.example" ".env"
}

if (-not (Test-Path "backend\.venv")) {
    python -m venv backend\.venv
}

& "$root\backend\.venv\Scripts\python.exe" -m pip install -r "$root\backend\requirements.txt"
Set-Location "$root\backend"
& "$root\backend\.venv\Scripts\python.exe" manage.py migrate
Start-Process -FilePath "$root\backend\.venv\Scripts\python.exe" -ArgumentList "manage.py runserver 127.0.0.1:8000" -WorkingDirectory "$root\backend"

Set-Location "$root\frontend"
if (-not (Test-Path ".env")) {
    Copy-Item ".env.example" ".env"
}
npm install
npm run dev
