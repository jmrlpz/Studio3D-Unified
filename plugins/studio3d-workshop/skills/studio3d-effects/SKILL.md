---
name: studio3d-effects
description: Check fluids, smoke, particle effects, caches and dissipation.
---

Use a fixed simulation clock and record source flux, voxel scale, velocity, decay and solid boundaries. Compare occupancy and mass across cache frames before retiming or shading.

## Inputs and limits

Known cell size, inflow interval, closed boundary mask and cache timestamps. Exclude intentional vents from leak tests.

## Procedure

For an explicit advection preview keep travel per substep below one cell. Compare scalar mass change to source minus outflow and decay. Reset the cache after changing resolution or collider motion. On the hero frame check object-space sampling, boundary normals and backlighting. Mark flipbooks and analytic plumes as approximations. Bake two guard frames either side of edits and compare replay.

| Symptom | Discriminating test | Next move |
|---|---|---|
| Plume vanishes | Inspect occupied cells before lighting | Check source key and dissipation units |
| Smoke leaks | Intersect density with solid mask | Refine moving boundary or substep |
| Pop after seek | Compare cache sequence and clock | Invalidate and rebuild affected span |

## Failure drill and recovery

Run from a provisioned Studio3D source directory. Choose a fresh output folder on repeat runs.

```powershell
.\studio3d.ps1 benchmark --suite knowledge --out "projects\effects drill"
```

Skipped cache sample, occupied solid cell and excessive advection distance. Inspect knowledge.json. Return to the last continuous cache before changing appearance.

Synthetic conservation and continuity checks. No CFD solver.
