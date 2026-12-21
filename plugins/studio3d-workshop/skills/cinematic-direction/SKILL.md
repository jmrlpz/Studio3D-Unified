---
name: cinematic-direction
description: Design realistic cameras, focal lengths, shot timing, lighting continuity, color grading and cinematic export.
---

# Cinematic direction

For motion timeline use `pdev.py clip` with FFmpeg and short clip. See the coordinator for paths. If unavailable, check focal length and adjacent frames.

Define shot intent, subject, blocking, focal length/sensor or field of view, focus distance, aperture, exposure and movement. Use reference lens characteristics rather than arbitrary camera shake, excessive shallow focus or bloom. Preserve continuity of screen direction, lighting, scale, timing and eye lines.

Use stable easing and physically plausible acceleration; use motivated camera movement and varied framing rather than constant orbit. Tie key effects to scene events, not unrelated timers. For loops or rewind, specify exact timeline length, frame indexing and deterministic event/animation state. Audio changes should be continuous at transitions and preserve synchronization.

Lock color management and use scene-linear compositing with a single output transform. Test exposure rolloff, highlight detail, motion blur, depth of field and compression. Render stills and short representative clips before full-length export. Keep real-time and master presets separate. Validate resolution, frame rate, frame count, audio sync, cut boundaries and loop seam. Avoid claiming offline rendering performance as gameplay FPS.
