# Experimental native brushed-metal comparison

**Off by default.** The standard adaptive command does not apply this shader. There is no public finish flag. On the clockmaker’s stand, the trial made the hero face brighter but did not clearly improve the alternate or make machining recognizable at 256×192. The no-finish corrected scene remains the default.

## Repeat the existing experiment

Use the repository's configured Python environment with Blender, Node and the normal locked dependencies. Run from the checkout. The input must be the *corrected* Scene.v1 sibling from the supported clockmaker’s bench stand, not the deliberately floating baseline. You can create it with `python -m studio3d adaptive --brief brief.txt --out bench-test --engine blender --apply-scoped --json` using this brief:

> Make a bench inspection stand for a small clockmaker’s workshop. Keep its brushed brass upright fixed to a dark timber base; show the joint clearly in an interactive tabletop review.

Then run the following with an unused output directory and the verified corrected source:

```python
from pathlib import Path
from studio3d.adaptive_direction import review_finish
from studio3d.adaptive_evidence import inspect_finish_pair
from studio3d.adaptive_native import build_native
from studio3d.base import digest

scene = Path("bench-test/candidate/scene.json")
pinned_sha = digest(scene)
out = Path("bench-finish-local")
out.mkdir()
control, candidate, evidence = (out / d for d in ("control", "candidate", "evidence"))
for stage in (control, candidate, evidence):
    stage.mkdir()
baseline = build_native(scene, control, comparison=True)
if baseline["status"] != "rendered":
    raise SystemExit(baseline)
trial = build_native(scene, candidate, comparison=True, finish={
    "kind": "brushed_metal", "asset_id": "upright", "axis": "z",
    "spacing_m": 0.0002,
})
if trial["status"] != "rendered":
    raise SystemExit(trial)
paired = inspect_finish_pair(control, candidate, evidence)
print(review_finish(control, candidate, paired, expected_scene_sha256=pinned_sha))
```

Use the paired crops and both full views. Look for a coherent directional reflection instead of granular noise, overscale stripes or loss of form. The crops and render metrics describe changes; they are not artistic scores. If either view is unconvincing, keep the original. An `eligible_for_review` result never changes the accepted scene. To restore or keep the earlier rendering, select the original corrected Scene.v1 and no-finish native derivative; do not overwrite either file.

## What was tested

- **Positive technical result.** Blender 4.3.2 Cycles CPU reopened both editable files with autoexec disabled. Both used 256×192, 64 samples, fixed camera/light/seed, AgX and no denoising. Only the upright’s native material graph changed; the approximately 252 mm² footprint stayed within 0.2 mm contact tolerance. The matched stages took 5.23 s and 4.68 s on the test host. Those times are not performance guarantees.
- **Bounds and transfer.** The recipe uses an applied local metre basis and one unshared conductor material. It accepts 0.07–1.00 mm characteristic spacing, one local axis, metallic at least 0.9 and base roughness 0.25–0.55. The tested setting was 0.20 mm, with a 16:1 directional ratio, 1.2 μm bump and at most 0.45 sidewall anisotropy. A separate 32×11×52 mm coupon reopened with the same physical spacing and local X direction. This establishes scale and parameter transfer, not visual improvement in a new scene.
- **Regression checks.** The review rejects mismatched lens, frame, camera aim, light position, native material scope or archived byte evidence. Tests using cloned receipts changed a protected material and intentionally steered both cameras away from the pinned look point; rejection left the original hashes unchanged. A real Blender probe also shared the conductor with a protected object in memory and verified refusal before any shader mutation. Receipt checks are checks of the declared render state, not authentication of camera pose from pixels.
- **Not established.** Photorealism, material preference, perceived brush direction, a wider subject/material set, Windows or GPU performance and browser parity. The two GLBs carry the same portable PBR scaffold and deliberately omit the native directional shader. Use the editable Blender file to inspect the experiment.
