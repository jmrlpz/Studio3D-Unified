---
name: studio3d-construction
description: Repair architectural landing gaps, terrain supports and hard surface modeling in Blender or glTF.
---

Measure the landing top minus both neighbours in metres. Z is up in Blender, Y in glTF. Move the landing by the opposite signed residual on world Z. Recheck profile masks, mesh normals, route and headroom.

## Inputs and limits

A frozen camera, evaluated bounds, intended joints and route radius. Exclude designed steps, deforming meshes and intentionally open sheets from rigid closed-surface tests.

## Procedure

Block load-bearing spans and support thickness at metre scale. Verify drainage falls and terrain cuts in a transverse section. Lay tread, riser and erosion detail only after the route clears. Refine primary volume, then joints, then bevels smaller than half the narrowest adjacent face. Keep modifier stacks and pivots in the editable source. Use evaluated vertices after scale application and [x,z,−y] at export. Inspect wire and normal passes, edge incidence and tiny triangles.

| Symptom | Discriminating test | Next move |
|---|---|---|
| Split joint visible | Probe both top surfaces at the seam | Apply one vertical transform with attached trim |
| Offset only after import | Compare world bounds and units | Fix conversion and rebaseline |
| Door blocked | Sweep body at shoulder and foot height | Check supports before shrinking colliders |

## Failure drill and recovery

Run from a provisioned Studio3D source directory. Choose a fresh output folder on repeat runs.

```powershell
.\studio3d.ps1 benchmark --suite arch --out "projects\construction drill"
```

Raised approach joint. Inspect arch/comparison and candidates under arch. Roll back with studio3d rollback --project PATH --to best. Static AABB traversal cannot certify arbitrary terrain.

Blender 5.2 evaluated bmesh, glTF 2.0, Three r187.

## Produce a formed reveal

When the deficiency is a flat, layered opening, use `studio3d.formed_surround.new_blender_surround` with explicit metric cross sections. It builds one editable annular solid with independent outside and bore contours and named face roles. It does not excavate the receiving wall. See the project production-surface-authoring guide.
