; Custom NSIS hooks for AI Video Studio Pro.
; Keep minimal — signing / SmartScreen still require a real Windows cert.

!macro customInstall
  DetailPrint "AI Video Studio Pro — post-install note"
  DetailPrint "API: first launch starts resources\\api\\python-runtime (port 8787)"
  DetailPrint "FFmpeg: ensure resources\\ffmpeg\\ffmpeg.exe exists or is on PATH"
  DetailPrint "If New Project fails with Failed to fetch: relaunch, free port 8787,"
  DetailPrint "  or reinstall from the latest windows-nsis-installer Actions artifact"
  DetailPrint "First-launch: open Settings → First-launch diagnostics"
!macroend

!macro customUnInstall
  DetailPrint "Removing AI Video Studio Pro shortcuts"
!macroend
