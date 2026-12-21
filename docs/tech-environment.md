# Ground rigid instances on measured terrain

This offline operator places a named rigid mesh on a named evaluated Blender terrain. It solves at actual basal vertices, not the object origin or a flat bounding box. Use it for rock footings, vegetation clumps with a rigid root pad, fixed debris, or other Z-up rigid props. Do not use it to validate a player route, solve flexible roots, grow vegetation, or infer ecological suitability.

**Run:** `studio3d tech run environment --request examples/tech_environment/request.json --out NEW_FOLDER` (when the technical registry is installed), or use the standalone controller:

```python
from pathlib import Path
from studio3d.tech_environment import run
metrics = run(Path("examples/tech_environment/request.json"), Path("projects/scatter-001"))
print(metrics["status"], metrics["placed"], metrics["native_contact"])
```

The source scene is trusted local input. Resolve `source_blend` relative to the request, without parent traversal, a drive, or a network URI. Choose a **new** output folder. The native launcher opens the existing scene with auto-execution disabled, caps Blender at two threads, and writes `scene.blend`, `metrics.json`, and a local `blender.log`. No render, download, script from the scene, global add-on install or paid service is used. The existing scene and prototype stay intact on disk. A new uniquely named collection contains separately editable object transforms sharing the existing mesh datablock. Edits to shared geometry affect every linked copy.

## Input and interpretation

The strict [request schema](../schemas/tech-environment.v1.json) and [working fixture](../examples/tech_environment/request.json) define all fields. The active scene must use one metre per Blender unit. Terrain may be transformed and use evaluated modifiers. The solver evaluates the active frame; the derivative does not dynamically track moving terrain.

| Setting | Meaning |
|---|---|
| `basal_vertices` | 3–64 distinct mesh-local vertex indices around the load-bearing base, spanning area in local XY and including a lowest vertex. Apply rotation and scale first. Use enough real witnesses to capture contact-critical features. The prototype is rigid, Z-up, and uses data-linked materials; its origin can be off-center. |
| `bounds_xy_m`, `exclusions_xy_m` | World-space [xmin, ymin, xmax, ymax] rectangles. A conservative disk enclosing the **basal witnesses**, not just the center, must fit inside the bounds and clear the exclusions. This does not guarantee crown/canopy clearance. |
| `min_spacing_m`, `scale_range` | Minimum distance between centers in world XY; never less than both basal radii combined. Scale is uniform, positive and relative to the applied prototype; yaw and scale are seeded. |
| `max_slope_deg`, `max_gap_m` | Maximum upward support slope at center and foot probes. Local Z follows the center normal. The operator settles to the lowest signed gap and rejects excessive rocking or unsupported feet/anchor. |
| `seed`, `count`, `attempt_budget` | Repeatable candidate sequence; hard limits of 5,000 accepted, 100,000 candidates. Requested count may not physically fit. Inspect `capacity_limited`, counts, gross density (per bounding rectangle area), and each rejection reason; the operator does not silently relax constraints. |
| `baseline_z_m` | Horizontal datum for the deliberately naive comparison; never used to make placements. A stronger separate baseline snaps each upright object at the terrain center while preserving XY, random yaw and scale. |

The planner uses a BVH of evaluated triangles in world space, downward rays to the **topmost** surface and a bounded neighbor grid. Triangular normals are transformed by the inverse transpose, including mirrored or nonuniform terrain transforms. Down-facing first hits are rejected, not skipped to search for conveniently hidden support. Multiple stacked surfaces mean outdoor topmost support only; cave floors and layers under a roof are out of scope.

`native_contact` comes from rereading the linked objects’ actual world matrices and basal mesh vertices. It reports positive gaps and negative penetration separately. Every nonempty instance set must have one witness per instance within 0.01 mm of support, penetration within that numeric tolerance, and all measured positive gaps below the requested bound (plus 0.01 mm rounding allowance). This is sampled static contact, **not** whole-mesh collision, soft soil, rigid-body physics, or photographic acceptance. Narrow cracks or intermediate peaks between samples may be missed; reduce the tolerance, add witnesses, or use full collision analysis when that matters. A saturated/empty search is a measured outcome, not a completed density target.

## Reproducible native evidence

Blender 5.2.2 LTS, CPU geometry only. Original diagnostic assets: two independently authored synthetic geometries; no external art or licenses. A saved derivative was reopened in a fresh Blender process. The [separate verifier](../examples/tech_environment/verify_reopen.py) uses Blender’s object-local raycast instead of the solver’s world BVH and recomputes contact, slopes, spacing, sharing and exclusions from the saved geometry.

| Input | Placed / basal witnesses | Mean absolute error, upright center snap → reopened | Worst reopened positive gap |
|---|---:|---:|---:|
| [Terraces, hole and steep scarp](../examples/tech_environment/evidence/terraces/metrics.json) | 42 / 168 | 15.643 mm → 0.00019 mm | 0.00081 mm |
| [Curved mirrored hillside, hole and upper shelf](../examples/tech_environment/evidence/curved/metrics.json) | 36 / 144 | 42.595 mm → 3.578 mm | 11.624 mm |

Both used the same 12 mm maximum and algorithm. The second case illustrates the limit: the foot touches, but some corners remain visibly off a curved bed; the operator does not bend geometry to fake perfect contact. Maximum measured penetration was under 0.001 mm on each. The [repeat test](../examples/tech_environment/evidence/repeat.json) matched all actual native matrices on the terrace case in two fresh processes. This is local version reproducibility, not a cross-Blender-version guarantee.

Both `evidence/terraces/scene.blend` and `evidence/curved/scene.blend` under `examples/tech_environment` are editable. The original sources are beside their respective requests; use the generator on a new path to recreate the design if needed. To repeat the independent check on a new run (new folder without an existing `reopen.json`):

```powershell
blender --factory-startup --disable-autoexec --background NEW_FOLDER/scene.blend --threads 2 --python-exit-code 1 --python examples/tech_environment/verify_reopen.py -- NEW_FOLDER/metrics.json
$env:STUDIO3D_TEST_NATIVE_ENVIRONMENT = "1"
python -B -m unittest discover -s tests -p test_tech_environment.py -v
```

Inside an already trusted Blender session, `scatter_grounded(terrain, prototype, settings, collection_name="New collection")` applies the native operation in memory. Use the controller for guaranteed fresh output handling and input hashing.

