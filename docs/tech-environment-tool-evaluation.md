# Supplemental workflow trial: streambank contacts and transitions

**Frozen base:** Studio3D Unified 2.1.0 / technical handoff `5b498f3`. **Host:** Blender 5.2.2 LTS (`d13f752e3b9c`), Cycles CPU, 2 threads, 6 denoised samples, 464 × 308, same assets, AgX, lighting and camera positions within the same bank. Independent native object-space raycasts on freshly reopened files; 49 basal samples per prop. Same agent ran the conditions: this is controlled engineering, not an independent model or preference benchmark. Active reasoning time, DRAM, GPU utilization, and token accounting are unavailable.

## Comparable operations

| Arm | What really ran | Scoped evidence |
|---|---|---|
| A | Direct `bpy`: seeded random XY, spacing, center ray, normal-aligned up, instanced mesh. | Editable native scene, 2 matched views and ray audit. |
| C | Actual public Unified `tech validate environment` and `tech run environment`: basal coordinate constraints, signed gap budget and slope. Original schema path, no new parameters. | Named editable mesh instances, same count/inputs. |
| E | Same Unified operator + actual native water-domain mesh as the new optional projected keepout (same ground/asset, same solver). | Same native editability, shoreline refusals and guard-only transfer to a crooked bank. |
| B (separate screen) | Actual pinned Legacy `studio.landscape` and `blender_audit.py` at `c13d33e41916323e941314dc0e676fde56a95bac`. | Legacy creates its own terrain, pool, and independent animated sedges, so **do not compare visual scores** to A/C/E. The second Legacy command read and inventoried A without changing it; by design it has no grounding or shore-contact test. |
| F (follow-on) | Same accepted E geometry, placements and render settings; replace terrain material-index assignments with native continuous world-height/noise wet-to-dry transition. | Shader-only matched pair; original slots remain; exact reprobe of primary E and F per-foot audit unchanged. |

Legacy exact inspected sources: `studio.py` SHA-256 `e86e4ed79260a30d04f3c22852aa16226bab5073052c40a0f1f2aa348e8a34ea`; `blender_audit.py` SHA-256 `2ce16f4523d7b07b7a1ccfbe2ff040a5264062c586c6617d8637659cf677728d`. Legacy's deterministic talus transfer + pool + native winds were valuable for a hydro-looking standalone blockout: 2,809 ground vertices; 47 editable, individually animated vegetation meshes; 0.075 s construction and 4.17 s one matched-setting CPU wide capture. It has no equivalent public contract for a user's correctly staged existing water domain and a shared authored prototype. Blender MCP protocol is evaluated by integration, not repeated here; a typed interactive inspect call would not replace terrain contact analysis. No third-party erosion/simulation install or film realism claim.

## What changed, and what did not

| Case / arm | Placed | Submerged sole(s) | Setback violations | Roots with >1 mm penetration | Worst float / penetration (mm) |
|---|---:|---:|---:|---:|---:|
| Primary A | 47 | 7 | 7 | 29 | 22.96 / 14.73 |
| Primary C | 47 | 6 | 6 | 1 | 9.55 / 2.74 |
| Primary E | 47 | **0** | **0** | 1 | 8.80 / 2.74 |
| Transfer C | 47 | 8 | 8 | 2 | 9.32 / 1.60 |
| Transfer E | 47 | **0** | **0** | 1 | 8.80 / 1.60 |

All A/C/E files use one shared native prototype mesh and separate native object transforms. Comparative mean absolute signed-gap magnitude is **not** monotonic: primary A **1.06 mm**, C **1.99 mm**, E **1.70 mm**. A can produce a deceptively low mean by tolerating penetrations. C/E seat sample witnesses rather than pushing the entire base into terrain; worst absolute faults and deep crossings matter more here. Native audit still found one between-witness penetration in each E bank, so neither E nor F is a whole-mesh root collision certificate. Exact support/base polygon or an authored rock/contact mesh is the right next pass where this matters. Water intrusion is from independent ray hits and the actual water level, not inferred from a footprint's center or pixels; the dense audit separately checks the declared water projection/setback.

First-arm ground/water visual critique from actual close images: C shows inappropriate partially submerged dry-bank sedges. E clears the visibly unwanted planted spots without globally thinning the bank. On E, soil colors still form a sawtooth where flat material-index boundaries track the triangulation. F removes this very specific artifact with a terrain-local procedural transition; 3,869 terrain vertices and 95 object transforms unchanged, all primary 2,303 reopened physical samples derived per footprint exactly unchanged. Remaining synthetic cues include the uniform plant silhouette, a visible square root proxy, rounded rocks and too uniform/opaque water. No transplant from F can repair those silhouette/optical issues; new geometry and a matched water optical study are appropriate. No independent photo-credibility score.

Primary command wall time (one call each, includes launch): A 0.89 s, C 1.36 s, E 1.27 s; on transfer C 1.39 s vs E 1.31 s. These are single observations, not speed rankings; E rejected 20/27 more candidates via the explicit contour (91/102 attempts total; C 72/76). Matched wide renders about 3 s and detail 3–4 s per arm. A PowerShell wrapper launch initially stripped the literal `--` separator; first failure and revised logs retained. Historical originals and canonical configuration unchanged.

## Recommended order

1. **Author** the geology, water surface and biome/prototype assets natively. For quick original terrain sketching, Legacy's terrain recipe may be valuable. Don't use it to overwrite an authoritative existing bank. If the water surface extends beyond the intended wet polygon, make a separate native mask object; it is the declared boundary, not a fluid/depth model.
2. **Ground** linked native props using Unified. Add the native polygon keepout only for vegetation/art direction that must stay dry: adding indiscriminately would remove desirable reeds. Guard applies to the conservative rooted footprint, not leaf overhang; use anchored submergence where species require it.
3. **Verify on a fresh reopen**, including wider/close camera and per-site root-penetration gate. Measure area and higher-resolution support where basal probes miss held-out texture geometry. If the primary flaw is stepped shader assignment, test the native wetness transition alone before changing light, silhouette, or water shader.
4. **Promote narrowly:** New optional v1 top-level `keepout` compiles the named evaluated object into an XY triangle hierarchy. It falls back to old behavior if omitted. Start from one static, authoritative water/path/feature coverage mesh; reject projections with no nondegenerate triangles. Set the physical margin explicitly. Not a liquid simulation or automated biome selector. Tiny holes below the represented mesh resolution cannot be recovered.

```json
"keepout": {"mesh": "Surveyed non-emergent water domain", "setback_m": 0.07}
```

For the public entrypoint, keep the rest of the existing request intact: `python -B -m studio3d tech validate environment --request FILE` and `python -B -m studio3d tech run environment --request FILE --out FRESH_FOLDER`. The original eight regressions (including no-overwrite and native reopen) plus three projection/concavity tests passed. The native material function returns a regular editable Blender node tree with no active global state/configuration.

## Evidence and reproduction

- Local evidence root: `Tool-Workflow-Evaluation/environment/streambank-v2/`. `PROTOCOL.md` predates execution. `operations.log`, `audit-summary.csv` and `SHA256SUMS.txt` are the traceability receipts.
- Open boards `PRIMARY-A-C-E.png`, `TRANSFER-C-E.png`, `SHADER-ONLY-E-F.png` and the lossless originals. B and F include editable native binaries and actual render logs. Source hashes, pose evidence and independent screenshots are organized under each arm.
- Native source, simple A, audits, and Legacy invocation: `examples/tech_environment/tool_workflow_bank.py`, run by Blender with `--factory-startup --disable-autoexec --background --threads 2 --python-exit-code 1`. Run `-- source --out NEW`, then `-- native --out NEW` on its source, or the public commands on generated request JSON. Use `-- check --out ARM_FOLDER` on each saved scene. Add `--transfer` on source and check for the held-out bank. Native shader-only follow-on is `examples/tech_environment/test_bank_material.py` on an E derivative.
- Next Astra 6.3 question: can species- and material-aware moisture/erosion meaningfully improve the same facade with equal physical limits? Separate actual hydrology observations (waterline and sediment shape across measured elevations) from plant distribution/shader/art hypotheses, then use a distinct validation terrain and a monotonic physical target not reducible to a single pretty image.
