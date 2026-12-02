# Prepare a Windows Python API bundle for electron-builder extraResources.
# Strategy: bundled venv site-packages + relocatable python-runtime (stdlib/home).
# A plain CI venv's pyvenv.cfg "home" points at the Actions toolcache path and
# breaks on end-user PCs — Electron must spawn python-runtime with PYTHONHOME.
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

# Copy the base interpreter (stdlib + DLLs) so the bundle is relocatable on
# machines that do not have the CI toolcache Python path.
$BasePrefix = & $Py -c "import sys; print(sys.base_prefix)"
if (-not $BasePrefix -or -not (Test-Path $BasePrefix)) {
  Write-Error "BLOCKER: could not resolve sys.base_prefix from venv python"
}
$Runtime = Join-Path $Stage "python-runtime"
Write-Host "==> Bundling relocatable python-runtime from $BasePrefix → $Runtime"
New-Item -ItemType Directory -Force -Path $Runtime | Out-Null

Get-ChildItem $BasePrefix -File -ErrorAction SilentlyContinue |
  Where-Object { $_.Name -match '^(python|vcruntime|ucrtbase|concrt|msvcp)' } |
  ForEach-Object { Copy-Item $_.FullName -Destination $Runtime -Force }

foreach ($dirName in @("DLLs", "Lib")) {
  $src = Join-Path $BasePrefix $dirName
  $dst = Join-Path $Runtime $dirName
  if (Test-Path $src) {
    # Skip base site-packages; app deps live in .venv\Lib\site-packages.
    robocopy $src $dst /E /XD site-packages __pycache__ /NFL /NDL /NJH /NJS /nc /ns /np | Out-Null
    if ($LASTEXITCODE -ge 8) { Write-Error "robocopy $dirName failed with code $LASTEXITCODE" }
  }
}

$RuntimePy = Join-Path $Runtime "python.exe"
if (-not (Test-Path $RuntimePy)) {
  Write-Error "BLOCKER: python-runtime\python.exe missing after copy"
}

$Site = Join-Path $Stage ".venv\Lib\site-packages"
if (-not (Test-Path $Site)) {
  Write-Error "BLOCKER: staged venv site-packages missing at $Site"
}

Write-Host "==> Verifying relocatable import path (PYTHONHOME + venv site-packages)"
$env:PYTHONHOME = $Runtime
$env:PYTHONPATH = "$Stage;$Site"
$env:PYTHONNOUSERSITE = "1"
Remove-Item Env:VIRTUAL_ENV -ErrorAction SilentlyContinue
& $RuntimePy -c "import sys; import fastapi, uvicorn; print('relocatable-ok', sys.executable)"
if ($LASTEXITCODE -ne 0) {
  Write-Error "BLOCKER: relocatable python-runtime failed to import fastapi/uvicorn"
}

# Record provenance for debugging field installs
@"
base_prefix=$BasePrefix
staged=$(Get-Date -Format o)
site_packages=$Site
"@ | Set-Content -Path (Join-Path $Runtime "avsp-runtime.txt") -Encoding utf8

Write-Host "API bundle ready (api sources + .venv site-packages + python-runtime)."
Write-Host "package-windows.ps1 will point electron-builder at packaging/staging when present."
