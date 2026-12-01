# Start the local FastAPI server on 127.0.0.1 only (Windows).
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$ApiDir = Join-Path $Root "apps\api"
$Py = Join-Path $ApiDir ".venv\Scripts\python.exe"

if (-not (Test-Path $Py)) {
  Write-Error "Missing API venv. Run scripts/bootstrap.sh (or create .venv and pip install -r requirements.txt)."
}

$env:AVSP_API_HOST = if ($env:AVSP_API_HOST) { $env:AVSP_API_HOST } else { "127.0.0.1" }
$env:AVSP_API_PORT = if ($env:AVSP_API_PORT) { $env:AVSP_API_PORT } else { "8787" }

Set-Location $ApiDir
& $Py -m uvicorn app.main:app --host $env:AVSP_API_HOST --port $env:AVSP_API_PORT
