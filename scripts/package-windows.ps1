# Native Windows packaging entrypoint for AI Video Studio Pro.
# Requires Node 20+, npm workspaces install, and (optionally) a code-signing cert.
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

Write-Host "==> AI Video Studio Pro — Windows NSIS package"
Write-Host "Host: $([System.Environment]::OSVersion.VersionString)"

Write-Host "==> npm install"
npm install

Write-Host "==> Production desktop build"
npm run build --workspace=apps/desktop

Write-Host "==> Prepare API venv bundle (bundled-venv strategy)"
& (Join-Path $Root "scripts\windows\prepare-api-bundle.ps1")

# Prefer the checked-in Windows config (staging API + venv). Never rewrite YAML
# with regex — that previously left bad indentation on filter sequence entries.
$StageApi = Join-Path $Root "packaging\staging\api"
$BuilderYml = Join-Path $Root "apps\desktop\electron-builder.yml"
$WindowsYml = Join-Path $Root "apps\desktop\electron-builder.windows.yml"
$ConfigPath = $BuilderYml
if ((Test-Path $StageApi) -and (Test-Path $WindowsYml)) {
  $ConfigPath = $WindowsYml
  Write-Host "Using staging API bundle with venv via electron-builder.windows.yml"
} elseif (Test-Path $StageApi) {
  Write-Host "WARNING: staging API present but electron-builder.windows.yml missing; using base config (venv excluded)."
}

Write-Host "==> FFmpeg drop-in (optional)"
& (Join-Path $Root "scripts\windows\prepare-ffmpeg.ps1")
if ($LASTEXITCODE -eq 2) {
  Write-Host "WARNING: FFmpeg binaries not staged — first-launch diagnostics will fail unless PATH has ffmpeg."
}

Write-Host "==> Packaging NSIS installer"
Set-Location (Join-Path $Root "apps\desktop")
# Validate YAML before electron-builder (surfaces indentation errors early)
node -e "const fs=require('fs'); const yaml=require('js-yaml'); yaml.load(fs.readFileSync(process.argv[1],'utf8')); console.log('config ok:', process.argv[1]);" $ConfigPath

npx electron-builder --win nsis --config (Split-Path -Leaf $ConfigPath)

Write-Host "Artifacts under apps/desktop/release/"
Get-ChildItem (Join-Path $Root "apps\desktop\release") -ErrorAction SilentlyContinue | Format-Table Name, Length
Write-Host "Signing: configure CSC_* env vars / cert before claiming a signed build."
Write-Host "Unsigned installer is still a valid local smoke artifact when produced here."
