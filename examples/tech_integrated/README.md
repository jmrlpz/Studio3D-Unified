# Ceramic relief bench: five technical operators, one editable scene

Open **[Ceramic-relief-bench.blend](evidence/Ceramic-relief-bench.blend)** in Blender or inspect the **[native A/B board](evidence/comparison.png)**. The file opens on **Bench overview**. Play frames 1–120 to see the brass marker move, switch to **Inspection lens** for the ceramic surface and machined scale, or select **Curved panel** and switch its shape-key value between 0 and 1. The leaf instances share a single editable source mesh. The before scene is [baseline.blend](evidence/baseline.blend). Neither file needs a plugin, server or external textures.

## Reproduce from scratch

From the checkout containing **all five** lanes, use the existing Studio3D Python environment with Blender installed:

```powershell
.\studio3d.cmd tech list
.\.venv\Scripts\python.exe -B examples\tech_integrated\run.py --out ".work\my first integrated bench"
```

The parent of the output directory must already exist (alternatively use `--out "my first integrated bench"` from the checkout). The directory itself must be new. This recipe runs `tech validate`, `tech run` and `tech verify` on each lane and stops on an unexpected disposition. It uses only first-party fixtures in the checkout, Blender in background with scripts disabled, two CPU threads, 256×192, 24 samples and seed 19. No GPU, network, ZIP or install. Normalized receipts bind each local request, handler and result; the integrated report records source, derivatives, native plates and independent readbacks.

**The scene lineage:** native geometry fixture → author the entire relief bench into **baseline.blend** → `tech run geometry` writes **geometry/candidate.blend** → `tech run environment` adds grounded plants to that exact derivative, producing **environment/scene.blend** → diagnose and repair the graded soil over its level backing, writing **supported-scene.blend** → apply the validated material, optics and motion controls to *named existing datablocks* and save **Ceramic-relief-bench.blend**. Reopen this final file in another Blender process before evaluating it. Nothing from a second generated scene is combined after the fact.

| Operator | Reopened native check | What it does not prove |
|---|---|---|
| Geometry | The active reversible shape key brings the separate witness-camera maximum from 4.156 px to 0.0000191 px; every vertex of the neighboring 169-vertex shell stays unchanged. | Registration only applies to known labeled measurements and calibrated cameras. |
| Materials | Principled roughness .680→.419, IOR 1.280→1.477, base RGB restored to the fit’s selected values on the panel itself. | The roughness and IOR are transferred from the published controlled synthetic ceramic swatch, not recovered from the combined beauty image. |
| Optics | Camera readback 2.4 m/f3.6→1.24075 m/f1.71491. An extra matched native ablation changes **only** focus/aperture on the final scene: median display contrast across 17 fixed scale marks increases .185→.322. | This is a displayed edge contrast check of a physical gauge, not a universal sharpness, realism or artistic score. The input PSF packet is a controlled synthetic calibration. |
| Environment | 85 data-linked plants, 340 independently checked feet, maximum absolute analytic grade residual 0.000000202 m; nearest plant spacing .1761 m. | No botanical realism, terrain reconstruction or deformable-plant physics claim. |
| Dynamics | The same original brass marker has an editable, continuous four-second track. Nine withheld native subframe positions stay within .7792 mm; virtual endpoint at frame 121 matches frame 1. | This is kinematic interpolation of a scaled synthetic motion capture fixture, not a force simulation or performance benchmark. |

Wide A/B is frame 31 of the overview; detail A/B is frame 1 of the inspection lens. Camera pose/intrinsics, time, render settings and color pipeline are locked within each pair. Held-out geometry and motion checks do not use the displayed differences. The isolated optical contrast pair is [baseline DOF on final geometry/material](evidence/focus-before-control.png) versus [corrected DOF](evidence/after-detail.png). The geometry and material/optics calibrations are licensed first-party test data, not novel production observations. The same-scene transfer, reopened native controls, actual frames and separate optical ablation are new integrated evidence.

The [execution report](evidence/integrated-report.json) records one run, not deterministic cross-machine .blend byte identity or a claim of AAA photorealism. Some raw Blender file IDs and process log timings can vary on regeneration. The retained hashes bind the preserved artifacts from this run; intermediate derivatives, receipts and logs are rebuilt in your chosen output directory.

## If a plinth pierces a sloped soil bed

**Recognize the defect:** a diagonal patch of the wooden backing shows through the bed. Snapping plants to the slope and moving the camera will not fix it. There are two different constraints: the **cover** is the soil’s top height minus the backing top; the **seating gap** is the soil bottom minus the backing top. Negative cover is exposed wood. A *small negative seating gap* can be an intentional foundation overlap; here the declared embed is 1 mm. A top-only plane has no seating gap to measure.

**Reproduce the first actual failure and both bounded refusal cases:**

```powershell
.\.venv\Scripts\python.exe -B examples\tech_integrated\run.py --support-demo --out "my support diagnosis"
```

The command opens [the preserved failed editable file](evidence/rejected-01/baseline.blend), audits the full shared footprint, and tests (1) a 5 mm maximum allowed downward movement and (2) a 5 mm maximum fill. Neither budget is sufficient; both must hold and preserve the original object poses, meshes and vertices. Under the intended limits (20 mm minimum cover, 1 mm embed, up to 200 mm lowering and 300 mm fill) it repairs only `Terrace soil`, its `Walnut garden box` and the named attached `Front brass reveal`. It saves a new **supported-scene.blend**, reopens it, then reports numeric results in **support-demo-report.json**. A correctly seated control returns **not_needed** and leaves the scene unchanged. On other scenes, undefined or overlapping surfaces, incomplete support or geometry the adapter cannot safely fill must be investigated, not forced.

**What the original missed:** [original matched capture](evidence/rejected-01/comparison.png). The unsigned visual appearance concealed a real sign reversal: the soil cover crossed **−71.700 mm to +113.080 mm** over **6.603 m²**; **30.224%** lay behind the wood. It was an open sheet, not a seated volume. The five original lane decisions all passed; none were testing that relationship. The manual intermediate at commit `ebed5f7` removed exposed wood but over-lowered the box (47.300 mm minimum cover). Do not use its dimensions as a recipe. The reusable repair instead computes the necessary displacement, preserves the existing grade surface/plant positions and creates the bottom and sides against the actual backing. The integration check independently ray-casts the evaluated plinth, clips the known rectangular grade at the zero-clearance plane and checks signed bottom embed after save/reopen. See [native support evidence](evidence/support-check.json).

The accepted native correction lowers the backing and its front reveal **91.702 mm**, leaving **20.002–204.782 mm** of cover, **0%** obscured area and **−1.000 mm** signed seating gap. The two holds, the seated no-op, reopened final controls and hashes are in the [actual original reproducer report](evidence/original-support-demo.json); the [manual intermediate readback](evidence/interim-manual-readback.json) identifies the recoverable earlier scene exactly. The general operator and independent rectangular check use opposite sign conventions for *embed* versus *signed seating gap*; +1 mm embed is −1 mm soil-bottom-minus-plinth-top.