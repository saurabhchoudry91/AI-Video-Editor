# Copy FFmpeg Windows binaries into packaging/ffmpeg-notes (extraResources → resources/ffmpeg).
# Does NOT download binaries automatically (licence / trust boundary).
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$Dest = Join-Path $Root "packaging\ffmpeg-notes"
$Src = $env:AVSP_FFMPEG_SRC

if (-not $Src) {
  Write-Host "Set AVSP_FFMPEG_SRC to a folder containing ffmpeg.exe and ffprobe.exe, then re-run."
  Write-Host "Dest remains: $Dest"
  if (-not (Test-Path (Join-Path $Dest "ffmpeg.exe"))) {
    Write-Host "BLOCKER: ffmpeg.exe not present — installer will rely on PATH at runtime."
    exit 2
  }
  exit 0
}

Copy-Item (Join-Path $Src "ffmpeg.exe") (Join-Path $Dest "ffmpeg.exe") -Force
Copy-Item (Join-Path $Src "ffprobe.exe") (Join-Path $Dest "ffprobe.exe") -Force
Write-Host "Copied ffmpeg.exe / ffprobe.exe into $Dest"
