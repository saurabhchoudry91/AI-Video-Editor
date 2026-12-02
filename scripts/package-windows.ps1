# Native Windows packaging entrypoint for AI Video Studio Pro.
# Requires Node 20+, npm workspaces install, and (optionally) a code-signing cert.
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

Write-Host "==> AI Video Studio Pro — Windows NSIS package"
Write-Host "Host: $([System.Environment]::OSVersion.VersionString)"
Write-Host "Build marker: includes Online/Offline connectivity UI (PR #8+) + relocatable python-runtime (PR #7)"

function Get-AppBuilderExe {
  return (Join-Path $Root "node_modules\app-builder-bin\win\x64\app-builder.exe")
}

function Ensure-AppBuilderBin {
  param([string]$Reason)
  $exe = Get-AppBuilderExe
  Write-Host "==> Ensure app-builder-bin ($Reason)"
  if (Test-Path $exe) {
    $len = (Get-Item $exe).Length
    Write-Host "    present: $exe ($len bytes)"
    return
  }
  Write-Host "    MISSING: $exe — reinstalling electron-builder + app-builder-bin at repo root"
  # Install at workspace root so the binary lands where electron-builder resolves it.
  npm install --no-audit --no-fund --no-save electron-builder@25.1.8 app-builder-bin@5.0.0-alpha.10
  if (-not (Test-Path $exe)) {
    # Nested install fallback (avoids hoist edge cases)
    npm install --no-audit --no-fund --install-strategy=nested --no-save app-builder-bin@5.0.0-alpha.10
  }
  if (-not (Test-Path $exe)) {
    throw "BLOCKER: app-builder.exe still missing at $exe after reinstall"
  }
  Write-Host "    restored: $exe ($((Get-Item $exe).Length) bytes)"
}

Write-Host "==> npm install"
npm install

Ensure-AppBuilderBin -Reason "after npm install"

Write-Host "==> Production desktop build"
npm run build --workspace=apps/desktop

Write-Host "==> Prepare API venv bundle (bundled-venv + relocatable python-runtime)"
& (Join-Path $Root "scripts\windows\prepare-api-bundle.ps1")

# Prefer the checked-in Windows config (staging API + venv). Never rewrite YAML
# with regex — that previously left bad indentation on filter sequence entries.
$StageApi = Join-Path $Root "packaging\staging\api"
$RuntimePy = Join-Path $StageApi "python-runtime\python.exe"
$SitePkgs = Join-Path $StageApi ".venv\Lib\site-packages"
if (-not (Test-Path $RuntimePy)) {
  throw "BLOCKER: missing $RuntimePy — prepare-api-bundle.ps1 must stage python-runtime"
}
if (-not (Test-Path $SitePkgs)) {
  throw "BLOCKER: missing $SitePkgs — prepare-api-bundle.ps1 must stage the venv"
}
$BuilderYml = Join-Path $Root "apps\desktop\electron-builder.yml"
$WindowsYml = Join-Path $Root "apps\desktop\electron-builder.windows.yml"
$ConfigPath = $BuilderYml
if ((Test-Path $StageApi) -and (Test-Path $WindowsYml)) {
  $ConfigPath = $WindowsYml
  Write-Host "Using staging API bundle with venv + python-runtime via electron-builder.windows.yml"
} elseif (Test-Path $StageApi) {
  Write-Host "WARNING: staging API present but electron-builder.windows.yml missing; using base config (venv excluded)."
}

Write-Host "==> FFmpeg drop-in (optional)"
& (Join-Path $Root "scripts\windows\prepare-ffmpeg.ps1")
if ($LASTEXITCODE -eq 2) {
  Write-Host "WARNING: FFmpeg binaries not staged — first-launch diagnostics will fail unless PATH has ffmpeg."
}

Write-Host "==> Packaging NSIS installer"
# Validate YAML before electron-builder (surfaces indentation errors early)
node -e "const fs=require('fs'); const yaml=require('js-yaml'); yaml.load(fs.readFileSync(process.argv[1],'utf8')); console.log('config ok:', process.argv[1]);" $ConfigPath

# electron-builder's "installing production dependencies" can run
# `npm install --production` against the workspace and prune root
# devDependencies (including app-builder-bin). Disable workspaces for that
# child npm, skip native rebuilds, and re-verify the binary immediately after.
$env:npm_config_workspaces = "false"
$env:npm_config_workspace = ""
# Prefer the local binary path on PATH as a belt-and-suspenders measure.
$env:PATH = "$(Join-Path $Root 'node_modules\app-builder-bin\win\x64');$env:PATH"

Ensure-AppBuilderBin -Reason "immediately before electron-builder"

# Run from monorepo root so resolution of hoisted electron-builder stays stable.
$projectDir = Join-Path $Root "apps\desktop"
$configLeaf = Split-Path -Leaf $ConfigPath
npx --no-install electron-builder --win nsis --projectDir $projectDir --config $configLeaf

# If builder pruned the tool mid-flight, surface a clear message (npx already failed).
if ($LASTEXITCODE -ne 0) {
  Ensure-AppBuilderBin -Reason "after failed electron-builder (diagnostic)"
  throw "electron-builder failed with exit code $LASTEXITCODE"
}

Write-Host "Artifacts under apps/desktop/release/"
Get-ChildItem (Join-Path $Root "apps\desktop\release") -ErrorAction SilentlyContinue | Format-Table Name, Length
Write-Host "Signing: configure CSC_* env vars / cert before claiming a signed build."
Write-Host "Unsigned installer is still a valid local smoke artifact when produced here."
