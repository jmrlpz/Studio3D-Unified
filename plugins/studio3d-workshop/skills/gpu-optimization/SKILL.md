---
name: gpu-optimization
description: Profile and optimize real-time GPU/CPU frame time, VRAM, textures, draws and shader passes without sacrificing required quality.
---

# GPU optimization

For p95 and misses use `pdev.py profile` with device CSV frame_ms. See the coordinator for paths. If unavailable, capture measured frame times.

Identify target hardware, real output/internal resolution, frame generation state, thermal/power profile, scene and camera path. Start with a warmed representative run; record raw frame times, not just average FPS. Use GPU timestamps or engine tools to identify CPU/GPU bound stages. Frame budgets: 30 FPS 33.33 ms; 60 FPS 16.67 ms; 120 FPS 8.33 ms.

Optimize largest measured cost first: draw submission, shadows, GI, reflections, transparency/overdraw, volumetrics, postprocessing, memory bandwidth or uploads. Avoid reducing every quality knob indiscriminately. Use instancing, culling, batching, streaming and supported compression as appropriate. Keep memory headroom for OS/driver and peak scene transitions. For an 8 GB GPU start conservatively with a project-specific VRAM target; measure actual dedicated memory before accepting.

Run comparable before/after captures with same resolution, scene, build, camera, duration and settings. Record median/p95/p99 frame times and stalls, peak dedicated VRAM if measured, CPU/GPU timing and image changes. The coordinator's `profile` summarizes CSV frame times. Never treat a CPU-only or synthetic test as hardware qualification. Report regressions and fallback quality tier.
