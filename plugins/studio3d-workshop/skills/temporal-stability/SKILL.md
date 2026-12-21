---
name: temporal-stability
description: Diagnose flicker, ghosting, shimmering, motion blur, temporal AA, upscaling and motion-vector artifacts.
---

# Temporal stability

For shot/track evidence use `pdev.py clip` with FFmpeg, OpenCV and video. See the coordinator for paths. If unavailable, inspect adjacent frame strips.

Capture static camera, slow pan, fast pan, disocclusion, foliage/hair/particles, high-contrast edges and camera cuts at fixed settings. Identify whether artifacts come from sampling, mip bias, animation noise, shadows, transparency, history or motion vectors.

Use correct jitter and motion-vector convention, including object and camera motion. Reset history on cuts, resolution changes and discontinuities. Reject or clamp history using depth, normal and neighborhood information; handle transparency/reactive masks per engine support. Avoid double temporal accumulation. Fix subpixel aliasing with proper mipmaps, anisotropic filtering, stable geometry and appropriate reconstruction before increasing sharpening. Check animated textures, skinning and particles separately.

Measure actual GPU/CPU frame times, not just displayed FPS with generated frames. Record internal and output resolution, upscaling mode, generated-frame status and latency where measured. Compare motion clips at identical settings; a still image alone cannot establish temporal quality. Preserve responsiveness and prevent regressions in UI/media overlays.
