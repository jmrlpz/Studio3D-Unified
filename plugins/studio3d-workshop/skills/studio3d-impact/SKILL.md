---
name: studio3d-impact
description: Configure Rapier fixed-step physics, fast impacts, collisions and destruction.
---

Measure clearance from the collider bottom in metres. Predict rest-drop time as sqrt(2h/g). Record first solver contact, minimum separation and repeated traces. Test fast bodies with continuous collision detection disabled and enabled.

## Inputs and limits

Collider dimensions, velocity, mass, inertia, gravity, damping and fixed clock. Free fall excludes drag and driven movement.

## Procedure

Keep render meshes separate. Place a unit mass sphere 4.905 m above a thin box at 9.81 m/s². Step at 120 Hz. Use event IDs, world point and normal to select a seeded fracture region. Conserve parent mass and check momentum before capping debris life and sleeping pieces. Restore snapshots and replay for rewind. For a suddenly appearing prop, step from before entry and log world position, projected box, spawn, LOD, near plane and cut. Pre-roll if creation is late.

| Symptom | Discriminating test | Next move |
|---|---|---|
| Late landing | Compare analytic clock and bottom clearance | Correct units, drag or update order |
| Thin floor crossed | Compare travel per step to thickness | Enable CCD selectively and test penetration |
| Prop pops in | Check frustum versus creation event | Repair spawn, clipping or LOD and resync audio |

## Failure drill and recovery

Run from a provisioned Studio3D source directory. Choose a fresh output folder on repeat runs.

```powershell
.\studio3d.ps1 benchmark --suite physics --out "projects\impact drill"
```

Incorrect gravity and disabled CCD. Inspect drop.json first contact and full trajectories. Restore last stable timestep before changing collision geometry.

Rapier 3D compat 0.21 WASM, JS. Impact fracture is a procedure only.
