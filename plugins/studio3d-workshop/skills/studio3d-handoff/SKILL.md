---
name: studio3d-handoff
description: Audit asset rights, checkpoint integrity, package recovery and portable delivery.
---

Freeze source hashes and tool versions. Select the best passing revision, verify every dependency and asset permission, then extract under a new path with spaces and rerun the offline route.

## Inputs and limits

Rights manifest, locked project, exact dependency graph and clean output. Exclude credentials, weights, private media, caches and unrelated work.

## Procedure

Resolve inputs below the approved root. Reject links and missing redistribution decisions. Store author, license, attribution and derivative hash. Keep workshop, runtime and evidence distinct. Verify CRC and SHA256 on extracted bytes. Launch the route and decode the movie. Record tool requirements, unsupported platforms, rollback and restart commands. A self-check leaves artistic acceptance pending.

| Symptom | Discriminating test | Next move |
|---|---|---|
| Changed evidence | Recompute locked hashes | Isolate altered bytes and use intact checkpoint |
| Missing license | Inspect rights separately from package metadata | Omit the asset or obtain permission |
| Stale reply | Compare task ID and base | Issue a fresh packet |

## Failure drill and recovery

Run from a provisioned Studio3D source directory. Choose a fresh output folder on repeat runs.

```powershell
.\studio3d.ps1 benchmark --suite portable --out "projects\handoff drill"
```

Fresh folder with spaces, file exchange and replay. Inspect portable.json. Keep the old archive until the clean copy launches.

Studio3D archive format 1, SHA256 and SQLite user version 1.
