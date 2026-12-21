# Materials tool evaluation: preserve packed data when the graph is editable

The question was narrow: can a local workflow recover the declared glTF packed roughness channel without breaking other consumers, and does an external channel extraction offer any quality gain? This did not compare complete scene/model builds or claim photographic credibility.

## What ran

Frozen protocol and full evidence are under `Studio3D-Benchmarks/Tool-Workflow-Evaluation/materials/`. The matched test used Blender 5.2.2 LTS, two CPU threads, Cycles 96×60, 12 samples, fixed seed/exposure and identical input maps. The primary curved composite used a glancing key and cooler alternate. Transfer used a beveled tile, different IOR/tint, independent alternate view and light, and a 47×35 packed bitmap. Real native EXRs and packed editable .blend files are in `orm-final/{primary,transfer}/`.

| Condition | Key | Cool | Transfer | Result |
| --- | ---: | ---: | ---: | --- |
| Explicit correct native: green from packed Non-Color | 0 | 0 | 0 | Reference |
| Deliberate bad native: blue from the shared sRGB branch | .032366 | .009557 | .005027 | Negative control only, not representative of native modeling |
| Actual FFmpeg PNG extract-green → Blender data input | 3.35e−8 | 1.51e−8 | 1.46e−8 | Exact decoded green bytes, near-identical rendering |
| Unified staged repair on the bad native graph | 0 | 0 | 0 | Exact matched interior, preserved sRGB consumer and reopened packed editable graph |

Numbers are mean absolute scene-linear RGB differences from the correct native path in a fixed interior region. Not calibrated material/appearance error. Each path rendered ~.037–.052 s per tiny view in this run; differences are not enough to rank renderer speed. FFmpeg 9.0 added ~.052–.053 s process/decoding, one call per material bitmap; no production time, model effort, RAM or GPU utilization extrapolation. The standalone FFmpeg result does not retain a link back to the packed channel in the editable graph. Unified check after correct native wiring is a no-op. Non-ORM procedural input was rejected without graph edits. Input source hashes remained unchanged; no external asset rights or provenance assumptions.

The carried-forward legacy swatch worker was separately executed with two roughness settings and CPU-only 96×64 broad/grazing captures, leaving editable `broad.blend` and `grazing.blend`. It generated the expected comparison, but creates a new swatch rather than repairing a user graph; it is not a matched output/quality arm. Material Maker is an optional authoring candidate according to the [upstream repository](https://github.com/RodZill4/material-maker); no executable was found in the provisioned locations inspected, and it was not installed or run. Blender MCP transport was scoped to the integration lane. This check does not require MCP, a new software install or a GPU.

## Practical order and executable adapter

1. **New editable materials**: native node graph first. Set color map and data map semantics explicitly; write green→roughness only when the producer declares glTF ORM/G. Be explicit about every semantic; do not infer map type from filename or histogram. Run `orm_roughness(mat)` only for an explicitly selected intended ORM chain.
2. **Existing authored materials with a wrong data route**: copy the material in a staged .blend, reassign it to the intended slots, inspect first, then `orm_roughness(staged_mat, apply=True)` to make a conditional branch-only correction. Reopen/review before selecting. The existing image and competing sRGB consumers are untouched. Packed source links and original UV sampling settings are preserved. Keep the original for rollback.
3. **A downstream tool needs a standalone grayscale map**: use verified FFmpeg channel extraction as a fallback. Compare bytes and set Non-Color in Blender; external flattening is unnecessary when the receiving graph can read the packed map directly. Do not use the packaged graph inspector as a grayscale normalizer.
4. **Unrecognized groups, custom packing, nonfile image, driven graphs, missing map data or artistic-layer changes**: abstain from auto-repair. Use native authoring and render checks, or use the existing masked-finish operator for controlled changes in the appearance of already correct linked roughness.

The adapter is deliberately narrow, has no file loader, subprocess, external API, telemetry or persistence, and is exposed from Blender Python as `from studio3d.tech_materials import orm_roughness`. It does not validate ambient occlusion, metallic, normals, file authenticity or screenshots; the caller supplies the declared semantics and a local staged material. Current proof is two synthetic fixtures, not a user scene or independent model study.

~~~text
blender -b --factory-startup --disable-autoexec -t 2 --python-exit-code 3 -P examples/tech_materials/orm_workflow_fixture.py -- projects/orm-check
~~~

The optional comparison fixture requires local FFmpeg to exercise the external arm, not for the reusable adapter. Explicit inspection remains importable without site packages. Full result SHA-256 `72ac032ea4dc74daa9861b4f520837b7f29f64c5a75614a1aeb44be8dce98a8f`.
