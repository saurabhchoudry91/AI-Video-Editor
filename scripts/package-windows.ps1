# Native Windows packaging entrypoint for AI Video Studio Pro.
# Requires Node 20+, npm workspaces install, and (optionally) a code-signing cert.
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

Write-Host "==> Building desktop renderer + electron main"
npm run build --workspace=apps/desktop

Write-Host "==> Packaging NSIS installer"
Set-Location (Join-Path $Root "apps/desktop")
npx electron-builder --win nsis --config electron-builder.yml

Write-Host "Artifacts under apps/desktop/release/"
Write-Host "Signing: configure CSC_* env vars / cert before claiming a signed build."
