# Motion Graphics (Remotion) — pending

Deterministic titles, lower-thirds, and end cards for AI Video Studio Pro.

## Status

**Remotion render path: pending.** Phase 5 ships a React composition scaffold
here for future Node-based Remotion renders. Offline production today uses
ASS + FFmpeg (`apps/api/app/services/motion_graphics.py`) which is previewable
and deterministic without a Remotion install.

## Why pending

Installing `@remotion/cli` / Chromium in the app environment is optional and
heavy. The API returns `remotion.status = "pending"` on motion endpoints so the
UI stays honest.

## Scaffold

| File | Role |
|------|------|
| `src/Root.tsx` | Composition registry |
| `src/TitleCard.tsx` | Opening title |
| `src/LowerThird.tsx` | Lower-third placard |
| `src/EndCard.tsx` | End card |

When Remotion is enabled later:

```bash
cd apps/motion-graphics
npm install
npx remotion render src/index.ts TitleCard out/title.mp4
```

Until then, call `POST /projects/{id}/motion/preview` for ASS/ffmpeg previews.
