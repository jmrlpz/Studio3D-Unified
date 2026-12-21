---
name: studio3d-interaction
description: Validate Three.js gameplay, input, save state and Playwright traversal.
---

Wait for assets and the ready signal. Assert simulation state separately from rendered output. Test a real collision, interaction, pause, resize, resume and recovery along one fixed keyboard route.

## Inputs and limits

GLB, spawn pose, body envelope, bindings and interaction radius. Exclude visual-only changes from control remediation.

## Procedure

Separate held input, simulation ticks and drawing. Clear held keys on blur. Apply events once per edge. Clamp frame debt after tab suspension. Version saves with world ID, simulation tick and active triggers. Reload into a fresh scene and compare state. Provide readable focus, remapping and controller dead zones for shipping controls. Dispose resources on unload. Keep the readiness check false on asset failure.

| Symptom | Discriminating test | Next move |
|---|---|---|
| Ready but empty | Inspect console and camera bounds | Repair loader before timing |
| Interaction stuck | Compare trigger radius and event count | Verify one edge and reachable trigger |
| Pause drift | Compare state before and after resize | Freeze simulation clock only |

## Failure drill and recovery

Run from a provisioned Studio3D source directory. Choose a fresh output folder on repeat runs.

```powershell
.\studio3d.ps1 benchmark --suite browser --out "projects\interaction drill"
```

Invalid GLB bytes and stuck E event. Inspect browser.json and negative.json inside the baseline candidate. Press R to reset the playable client. Rebuild from an accepted revision after a load error.

Three r187 and Playwright. Keyboard demo only. Save and controller checks require host integration.
