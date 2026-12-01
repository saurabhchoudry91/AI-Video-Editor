# Prepare a Windows Python venv beside apps/api for electron-builder extraResources.
# Strategy: bundled venv (not PyInstaller). Documented in docs/packaging-windows.md.
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$Api = Join-Path $Root "apps\api"
$Venv = Join-Path $Api ".venv"
$Py = Join-Path $Venv "Scripts\python.exe"

Write-Host "==> Preparing API venv at $Venv"

if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
  Write-Error "BLOCKER: python not on PATH. Install Python 3.11+ (64-bit) for Windows."
}

if (-not (Test-Path $Py)) {
  python -m venv $Venv
}

& $Py -m pip install --upgrade pip
& $Py -m pip install -r (Join-Path $Api "requirements.txt")

# electron-builder.yml excludes .venv by default to keep Linux checkouts small.
# Staging copy used only for Windows packaging:
$Stage = Join-Path $Root "packaging\staging\api"
if (Test-Path $Stage) { Remove-Item -Recurse -Force $Stage }
New-Item -ItemType Directory -Force -Path $Stage | Out-Null
Write-Host "==> Staging API + venv to $Stage"
robocopy $Api $Stage /E /XD __pycache__ .pytest_cache tests /NFL /NDL /NJH /NJS /nc /ns /np | Out-Null
# robocopy exit codes 0-7 are success
if ($LASTEXITCODE -ge 8) { Write-Error "robocopy failed with code $LASTEXITCODE" }

Write-Host "API bundle ready. package-windows.ps1 will point electron-builder at packaging/staging when present."
