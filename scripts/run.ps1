$ErrorActionPreference = 'Stop'
$dashboard = Join-Path (Split-Path -Parent $PSScriptRoot) 'dashboard'
$python = Join-Path $dashboard '.venv-local/Scripts/python.exe'
$config = Join-Path $dashboard '.env'
$app = Join-Path $dashboard 'app.py'

if (!(Test-Path -LiteralPath $python -PathType Leaf)) {
    throw 'Interpreter dashboard tidak ditemukan. Jalankan scripts/setup.ps1 terlebih dahulu.'
}
if (!(Test-Path -LiteralPath $config -PathType Leaf)) {
    throw 'dashboard/.env tidak ditemukan. Salin .env.example dan isi konfigurasi lokal.'
}
if (!(Test-Path -LiteralPath $app -PathType Leaf)) {
    throw 'Entry point dashboard/app.py tidak ditemukan.'
}
Push-Location -LiteralPath $dashboard
try {
    & $python $app
    if ($LASTEXITCODE -ne 0) { throw "Flask berhenti dengan kode $LASTEXITCODE." }
} finally {
    Pop-Location
}
