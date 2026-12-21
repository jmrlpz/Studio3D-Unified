# Geometry tool study: coded plates, native mesh controls, and a separate witness

This is a deterministic engineering comparison, not the blinded headline model comparison. No historical benchmark asset, participant output, or baseline was rerun or edited.

## What ran

- **A: direct Blender 5.2.2 LTS (d13f752e3b9c).** Two calibrated rays intersected using native mathutils; a scripted Euclidean taper preserves the authored zero-weight group, with ordinary Blender shape-key output. The native script is a small reproducible implementation, not the best work an artist could do.
- **B: frozen Legacy PDev c13d33e41916323e941314dc0e676fde56a95bac.** Ran its unmodified Blender-child `cycles_lab.py -- audit` against the same original and accepted blade. That action verifies evaluated bounds, topology and sampled BVH crossings but does not solve correspondences or edit. The same blade topology has 384 faces and 80 intentional open boundary edges, with zero mixed winding, zero-area faces or reported nonadjacent self-crossing pairs before and after. Whole-view or support inference from these counters is unwarranted.
- **C: Studio3D Unified 5b498f35a1f2d6c708053e81fcbcfc40c7c7f65e.** Ran the public `tech run geometry` CLI on the very same nearest-pixel fit observations given to A, with its geodesic field plus native reopen, protected geometry and held camera gates.
- **D: OpenCV 5.1.0, CPython 3.15.2, NumPy 2.5.5.** Connected components measured explicit RGB technical IDs in actual native Blender PNGs. D only labels pixels and cannot modify a mesh. The base Unified Python environment lacks cv2; external host OpenCV performs a JSON-only handoff, no installs. The RGB technique is not supposed to operate over arbitrary RGB beauty frames.
- **E: D then C.** Better fitted pixel measurements supplied to the *same* Unified solve, with unchanged witness, asset, and scene/render settings. The legacy audit checks the editable output after transfer, not a required dependency.

The tagged renderer produced source and analytic teacher for an asymmetric curved botanical blade (425 vertices), then a separate corrugated fairing cage (315 vertices). Source meshes have a teacher independent of the solver, fixed native 3D mates, two calibrated training cameras and one withheld camera. The teacher is for control evaluation only, not available as an input to any tested reconstruction path. Nearest-pixel labels are obtained by quantizing the calibrated target coordinates, simulating manual clicks with controlled error; no claim about human annotation effort. The three fittings use the same 8-sample 512×384 CPU Cycles settings and render matched/alternate views from reopened native files. Only fitting measurements differ between C and E; exact held-camera errors use Blender's projector on evaluated scene geometry vs the analytic teacher. The measured topology and numerical results are meaningful; the plainly synthetic matte subjects are not photorealistic acceptance cases.

| Fixture, approach | Anchor position RMSE (mm) | Whole cage RMSE (mm) | Exact withheld max (px) |
|---|---:|---:|---:|
| Blade original | 15.362 | 5.971 | 8.251 |
| Blade direct native | 0.870 | 3.077 | 0.705 |
| Blade Unified with nearest-pixel labels | 0.878 | 2.799 | 0.710 |
| Blade coded OpenCV + same Unified | 0.329 | 2.772 | 0.255 |
| Fairing original | 22.865 | 9.953 | 11.418 |
| Fairing direct native | 0.974 | 3.762 | 0.533 |
| Fairing Unified with nearest-pixel labels | 0.976 | 2.395 | 0.526 |
| Fairing coded OpenCV + same Unified | 0.311 | 2.336 | 0.166 |

All derivatives reopened with editable shape keys and exactly 0 mm movement at tested protected vertices. In the matched and alternate renders, the local surface response changes, but the differences among repaired contours are subtle. The OpenCV gain mainly improves **landmarks in both fixtures**; it does not close the residual between landmarks. A duplicate red ID on a real rendered target plate returned exit 2 with no geometry request; missing and clipped markers also refuse in focused tests. An OpenCV success is only a measurement: it does not prove the camera, marked vertex ID, optical calibration, or shape is right.

A single fairing process measurement (including launch/IO) recorded 0.843 s direct native, 1.077 s Unified from prepared points, and 0.212 s coded extraction + 1.023 s Unified. Each view render took about 2.9–3.9 s in this concurrent Windows session. Legacy's in-process audit took 0.005–0.007 s, excluding Blender launch. No repeated timing sample or tool/model-efficiency conclusion, and no model token, cost, CPU utilization or peak-memory telemetry. The added extraction is justified when manual point precision or repeated acquisition matters, not as a measured speed win. GPU was not used for rendering.

## Use the strongest tools in sequence only when applicable

- For an arbitrary uncalibrated photo, start with explicit visibility, camera and scale uncertainty. Choose operator-measured frames, native sculpting, or true calibrated multi-image reconstruction; do not run the coded detector on normal photos, and do not hallucinate exact depth.
- For available technical reference captures, use a synchronized **RGB8 diagnostic layer** with explicit pure RGB bit IDs (red/green/blue or nonblack combinations), dark background and compact separated marks. Use a separate witness acquired by another camera, never fed to the laser/coded training acquisition. Choose a direct Blender or Unified control cage according to whether guarded geodesic behavior actually helps.
- Prefer `bpy` when native shape complexity, rigging, animation, topology replacement, or unknown design intent dominates. Keep optional mesh audit after the edit if an actual topology/self-crossing question remains. An intentional open boundary is not a request to seal the mesh.
- Depth Anything V2 Small ONNX: the audited adapter expects an exact local graph hash. CPU ONNX Runtime 1.31.0 is present on Python 3.13, but no eligible local graph was found in checked workspace/cache locations; no weights downloaded and no inference. Relative inverse depth would be upstream qualitative guidance, not an interchangeable metre-scale fit. Craft-Anything was not on this lane's PATH and was not executed; Blender MCP probing is handled once in integration, not as a duplicate geometry test.

## Reproduce the supplement

Example in a new relative folder using trusted local files:
```text
blender -b --factory-startup --disable-autoexec -t 2 --python-exit-code 1 --python examples/tool_geometry/native_study.py -- build NEW_BLADE_FOLDER blade
python -B -m studio3d.coded_plates NEW_BLADE_FOLDER/plates.json --name measured
python -B -m studio3d tech run geometry --request NEW_BLADE_FOLDER/measured.request.json --out NEW_BLADE_FOLDER/measured-geometry
python -B -m unittest discover -s tests -p test_coded_plates.py -v
```

Use the OpenCV-provisioned host interpreter for acquisition/tests, the provisioned Unified Python for the `tech` operator. The acquisition schema has only `schema:studio3d.coded-plates.v1`, relative `template` (a known good geometry request), training-camera `plates` map (local PNGs exactly matching width and height), `rgb_ids` in anchor order and [minimum, maximum] `component_area_px`. Confidence gating rejects area, compactness and border problems. It never reads a withheld image. Outputs a fresh `NAME.request.json` and `NAME.measurements.json` beside config; rejected measurement keeps only a diagnostic receipt. Nothing publishes to the live project. Repeat on `fairing` with an empty folder to reproduce transfer.

The user-owned evidence is under `Studio3D-Benchmarks/Tool-Workflow-Evaluation/geometry/`: `blade/MATCHED-ALTERNATE.png`, `fairing/MATCHED-ALTERNATE.png`, both input and candidate .blend files per condition, independent `*-view/inspection.json`, locally measured logs, negative receipt, Legacy reports, metrics CSVs, and artifact hashes. No source scene was silently overwritten.
