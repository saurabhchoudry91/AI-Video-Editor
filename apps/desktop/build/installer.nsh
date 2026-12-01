; Custom NSIS hooks for AI Video Studio Pro.
; Keep minimal — signing / SmartScreen still require a real Windows cert.

!macro customInstall
  DetailPrint "AI Video Studio Pro — post-install note"
  DetailPrint "FFmpeg: ensure resources\\ffmpeg\\ffmpeg.exe exists or is on PATH"
  DetailPrint "First-launch: open Settings → First-launch diagnostics"
!macroend

!macro customUnInstall
  DetailPrint "Removing AI Video Studio Pro shortcuts"
!macroend
