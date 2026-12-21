# Historical study: transfer a matched-camera still receipt into a time-indexed native receipt

**Baseline.** The coordinator sealed the integrated pre-study state at `74807b771d4b01fa885fd8767537a560d76984a3`. This is an additive proof in the dynamics lane, not an update or rerender of any historical submission or a new model benchmark.

## What the historical evidence actually supports

Source: `Studio3D-Benchmarks/controller/Astra62-Ultra-Direct-Fixed-20261220/` on Joe's Windows computer. The controller's `OPERATOR-KEY.json` identifies the three original `operator/seal.json` files. I recalculated and matched all three source scene hashes, all nine final PNG hashes, three reopening/scene evidence hashes and three timing receipt hashes. The three technical measurement files reference those exact scene hashes. Reopened each original .blend in a new Blender 5.2.2 factory-startup background process with autoexec disabled and two threads, ran only the new readback script, and rehashed the originals unchanged. No participant script or render was run. Full hashes are in [historical-receipts.json](../examples/tech_dynamics/evidence/historical-transfer/historical-receipts.json).

| Source mapping from controller key | Independent camera receipt | Selected original participant receipt |
|---|---|---|
| View-2c933c / Unified assisted | `technical/paired-assisted-measured.json` | `reopened-evidence.json`, `final-wall.json` |
| View-56a271 / native only | `technical/paired-native-measured.json` | `scene-evidence.json`, `final-beauty-matched-alternate.run.json` |
| View-220393 / Legacy | `technical/legacy-C-measured.json` | `reopening.json`, `times.jsonl` |

1. **Pin the role, not whichever camera is selected.** The independent data measures matched and alternate by name, world matrix, position, forward/up angle, focal length, sensor, shift, and DOF; all store frame 1 while the active camera is Beauty/beauty. All matched/alternate lenses are 70 mm. The fresh inventory preserved those distinct roles, identified variable beauty focal lengths (62/69/66 mm), and recorded no Actions or camera markers in any historical .blend. The two sequencer-enabled scenes had zero strips; an enabled flag alone is not evidence of a composited result.
2. **Bind receipts to the real reopened file and preserve evidence classes.** File identity ↔ observed native transform is stronger than a participant assertion, while a rendered still and a wall timer are still separate evidence. Unified records 36.741 s total wall for that final invocation, native 25.044 s and Legacy lists per-view durations summing to 39.382 s for its three finals. Boundaries are not harmonized: these quantities measure work, not scene time, playback speed, FPS or quality. There is no trajectory, event replay, temporal stability, editorial continuity, independent token accounting, or visually equivalent model-performance claim in these three still submissions.

## What changed and what passed

Reusable proof code: [audit_timeline.py](../examples/tech_dynamics/audit_timeline.py) reads a typed contract of independent observed states indexed by rational ticks. While in Blender it evaluates the **active** camera and named actor through the dependency graph, checks camera identity, both world translations, forward and up errors, perspective focal length, actual FPS/FPS base, world unit scale and the half-open real presentation range. It restores the selected frame and camera and never saves. The optional hero-only mode is a deliberately weak control, not the acceptance policy. [verify_timeline_study.py](../examples/tech_dynamics/verify_timeline_study.py) opens each derivative in an independent native process and binds the receipt to its scene SHA-256; the top-level summary binds the common contract hash.

New synthetic subject: a moving scanner carriage with a second-harmonic lateral sweep and independently described, tracked camera. Used 16 integral-frame inputs to fit the path; the independent analytic reference supplies 10 expected times, including interior quarter frames and the virtual loop endpoint. Training and held-out times are separate; the periodic analytic generator is shared between both so this checks reconstruction and readback in controlled conditions, not generalization to noisy captured motion. Real playback is 48 frames at 24 fps over 2 seconds. The last sample is the virtual frame 49, not an extra playback frame.

| Separately reopened .blend | Frame 1 only, before | Full clock + poses, after | Actual reason |
|---|---|---|---|
| Correct | Pass | Pass | Max carriage error 0.248 mm, camera error 0.287 mm, orientation error 0.00147°, lens error 0 |
| Retime (FPS base 1.001 instead of 1.0) | Pass | Reject | 23.976023 effective FPS although poses at frame indices are unchanged |
| Mid-sequence camera-marker switch | Pass | Reject | Exact pose and lens preserved; wrong active camera at six samples beginning at tick 96 |
| Mid-sequence lens adjustment | Pass | Reject | Four missed lens errors, peak 4 mm; first and virtual last lens are unchanged |

The three mutations isolate distinct failures and share the correct first frame. Frame-1-only scoring admitted 3/3 bad candidates; the reusable audit rejected 3/3 and kept the correct candidate. See [summary](../examples/tech_dynamics/evidence/historical-transfer/summary.json), [locked contract](../examples/tech_dynamics/evidence/historical-transfer/timeline-contract.json) and the editable scenes and detailed measurements in their [evidence directory](../examples/tech_dynamics/evidence/historical-transfer/). Last-frame equality alone would still miss the off-hero lens regression. Contract samples do not prove behavior between them; protect known transitions on both sides and increase cadence against fast motion before adopting it on production content.

~~~powershell
.\.venv\Scripts\python.exe -B examples/tech_dynamics/verify_timeline_study.py --out projects/timeline-study
~~~

Optional `--historical-controller` points to the locally authorized fixed apple controller when its original sealed files are still accessible; the native scanner test needs no historical files. Do not ship the controller key to blind reviewers.

## What Astra 6.3 should still judge

Decide whether a focal-length change or cut actually belongs in the shot, which optical and temporal landmarks to freeze, and whether the trajectory, parallax, occlusion and exposure tell the intended cinematic story. Derive an independent observed contract from production source with timing uncertainty, decide focal breathing/timing tolerances, and inspect native playback, cuts, velocity in screen space, motion blur, new depth/detail and stability across a held-out view. This audit verifies a narrow trajectory/rate/optical contract; it doesn't test all intrinsics, interpolation between audited times, edits outside named objects, codec/audio sync, raster appearance, real game physics, render throughput or any model equivalence.
