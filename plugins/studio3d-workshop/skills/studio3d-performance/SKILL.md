---
name: studio3d-performance
description: Measure real-time performance, frame pacing, memory pressure and portability in WebGL.
---

Separate traced diagnostics from speed. Warm the same camera route three times at fixed size. Compare p50, p95, p99 and stutters with the contract and log renderer, VRAM and browser version.

## Inputs and limits

Fixed replay, physical resolution, display cadence, acceleration identity and stutter budget. Exclude screenshot, shader compilation and software renderer runs from device claims.

## Procedure

Record CPU and GPU timers separately where available. Test fill cost by halving internal width and height on a diagnostic pass. If insensitive, count calls, scene updates and uploads. Instance repeated static meshes, cull outside the frustum and stream heavy textures with a budget. Verify silhouette and LOD transition crops before retaining an optimization. Repeat after warm-up. Probe resource growth across reloads. Keep reduced tiers opt-in.

| Symptom | Discriminating test | Next move |
|---|---|---|
| Regular frame ceiling | Compare refresh interval and GPU load | Report vsync limitation |
| Late spikes | Test cold then hot traversal | Precompile affected variant |
| VRAM exhausted | Inspect model and renderer overlap | Serialize and reduce preview batch only |

## Failure drill and recovery

Run from a provisioned Studio3D source directory. Choose a fresh output folder on repeat runs.

```powershell
.\studio3d.ps1 benchmark --suite browser --out "projects\performance drill"
```

Broken loader and stuck interaction are correctness controls. Inspect timing.json separately. Restore prior quality tier if matched frames regress.

Playwright and Three r187. RAF measures presentation cadence. No hardware timestamp query.
