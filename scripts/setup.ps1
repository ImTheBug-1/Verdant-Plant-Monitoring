$ErrorActionPreference = 'Stop'
$dashboard = Join-Path (Split-Path -Parent $PSScriptRoot) 'dashboard'
$venv = Join-Path $dashboard '.venv-local'
$python = Join-Path $venv 'Scripts/python.exe'
$requirements = Join-Path $dashboard 'requirements.txt'
$template = Join-Path $dashboard '.env.example'
$config = Join-Path $dashboard '.env'

if (!(Test-Path -LiteralPath $requirements -PathType Leaf) -or !(Test-Path -LiteralPath $template -PathType Leaf)) {
    throw 'requirements.txt atau .env.example tidak ditemukan di dashboard.'
}
if (!(Test-Path -LiteralPath $venv)) {
    if (!(Get-Command py -ErrorAction SilentlyContinue)) {
        throw 'Python Launcher (py) diperlukan. Pasang Python 3.12 beserta launcher.'
    }
    & py -3.12 -m venv $venv
    if ($LASTEXITCODE -ne 0) { throw 'Gagal membuat virtual environment Python 3.12.' }
}
if (!(Test-Path -LiteralPath $python -PathType Leaf)) {
    throw 'Interpreter .venv-local tidak ditemukan. Periksa virtual environment lokal.'
}
& $python -c 'import sys; sys.exit(sys.version_info[:2] != (3, 12))'
if ($LASTEXITCODE -ne 0) { throw 'Virtual environment harus memakai Python 3.12.' }
& $python -m pip install -r $requirements
if ($LASTEXITCODE -ne 0) { throw 'Instalasi dependency dashboard gagal.' }
if (!(Test-Path -LiteralPath $config)) {
    [IO.File]::Copy($template, $config, $false)
    Write-Host 'Template disalin ke dashboard/.env. Isi konfigurasi lokal sebelum menjalankan Flask.'
} elseif (!(Test-Path -LiteralPath $config -PathType Leaf)) {
    throw 'dashboard/.env harus berupa file.'
} else {
    Write-Host 'dashboard/.env sudah tersedia.'
}
