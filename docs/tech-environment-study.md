# Environment study: whole-sole contact is not a lowest-point check

Pre-study freeze: `74807b771d4b01fa885fd8767537a560d76984a3`. The admitted tabletop benchmark was read, not regenerated, changed or scored. This note intentionally does not map experiment IDs to tools or rank any image.

## What the table actually establishes

One anonymized direct-trial technical receipt, **SHA-256 `73ead8c30932cacc2caff50ec7927a08b7baadbc8a23f58381dffeb41e05650d`**, is the paired support-measurement JSON under the `technical/` directory of the admitted `Astra62-Ultra-Direct-Fixed-20261220` packet. Its linked native scene has SHA-256 **`305e2a1e770ceb55676ed56349307413c9d0597ab362fd60458214192d2286ed`** (local link in the matching read log, SHA-256 **`bbac523f03b7515bcbb22b404a5d9ef9a8992c823c8fb5edf4bf7069f3d33972`**). Match these digests rather than joining to any review image or identity. It recorded 1,442 downward basal checks with 1,442 support hits and approximately zero minimum signed gap against a flat support plane. It explicitly limits itself to viewport-evaluated mesh, planar support, and sampled rays.

A fresh read-only geometry inspection of that exact linked digest, with embedded execution disabled and without rendering or invoking any historical script, found the table's highest point at **0 mm**. The raw fruit cage minimum was **−0.271 mm**; the current evaluated minimum was **0 mm**. Both viewport and render levels for its Catmull–Clark modifier were 2, with 34,562 evaluated vertices measured for the viewport. A raw cage or object-origin diagnostic would therefore misstate basal contact. No file was rewritten.

**Transfer, not an observed historical technique:** Measure current evaluated geometry and use contact metrics to qualify what a near-ground visual cue actually means. The source receipt does not establish a complete support field, force balance, or whether separate lower lobes should all carry load. Its near-zero minimum is valid within its stated scope, but would be a weak acceptance gate for a portable asset with separately load-bearing feet. Soft shadows conventionally suggest grounding, but cannot prove it.

## Executable promotion

The new [contact pad operator](../studio3d/tech_contact_pads.py) takes 2–12 explicit, disjoint, convex planar load-bearing soles as ordered **evaluated vertex indices**. It uses the pre-study exact clipping primitive per sole instead of treating the intentionally empty space between feet as a solid base. A threshold pair gives actual area in a signed near-contact band. It computes the intersection of allowable world-Z offsets for the entire assembly, labels the two pads responsible for a conflicting offset, and refuses moving an assembly with incomplete support, a slot hidden between corners, overlapping terrain layers, out-of-bounds motion, or too little area in contact tolerance. It reapplies the contact analysis after native evaluation and rolls back unexpected changes. This is exact for the stated piecewise-planar geometry within numeric tolerance, not a visual grade.

```python
from studio3d.tech_contact_pads import audit_contact_pads, correct_contact_pads
soles = {"left": [0,1,2,3], "right": [8,9,10,11], "rear": [16,17,18,19]}
policy = {"max_air_m": .0025, "max_embed_m": .0005,
          "contact_band_m": .0015, "min_contact_fraction": .85}
report = audit_contact_pads(terrain, stand, soles, policy)
checked = correct_contact_pads(terrain, stand, soles, policy)  # explicit edit; refusal leaves pose untouched
```

### New, unseen native control

The test did not use an apple, tabletop, or historic source geometry. It built a new editable three-sole survey-instrument stand, a milled mounting slab with shallow slope (three support patches), a lowered-rear control, and a rear slot. An evaluated shape key moves all soles 3 mm relative to the raw cage; the operator correctly measured solved geometry. CPU geometry only; no render or aesthetic claim.

| Unseen fixture | Verified outcome |
|---|---|
| Correctable uneven slab | Before: evaluated minimum gap **13.818 mm**, none of the soles in tolerance. After shared **−14.318 mm** movement: all three sole areas in specified **−0.500 mm to +1.500 mm** near-contact band. Separate native reopen used 81 object-local rays per sole; **243/243** in band, maximum positive gap **1.444 mm**. Submillimetre positive gaps are tolerated, not described as literal contact. |
| Lowered rear patch | The global minimum still read **−0.500 mm**, but the rear had gaps up to **10.270 mm**. No shared admissible elevation: operator refused without moving the assembly. |
| Hidden slot under rear | Its four corner probes were valid, but a **44 mm** interior slot cut through **10.0%** of the sole. Exact clipped coverage found the hole and refused without moving the assembly. |

Editable derivative and machine-readable [native measurements](../examples/tech_environment/evidence/study-pads/measurements.json) and [independent reopen report](../examples/tech_environment/evidence/study-pads/reopen.json) are in `examples/tech_environment/evidence/study-pads/`. To repeat:

```powershell
python -B -m unittest discover -s tests -p test_tech_contact_pads.py -v
blender --factory-startup --disable-autoexec --background --threads 2 --python-exit-code 1 --python examples/tech_environment/test_contact_pads_native.py -- --out NEW_PAD_TEST
blender --factory-startup --disable-autoexec --background NEW_PAD_TEST/three-contact-stand.blend --threads 2 --python-exit-code 1 --python examples/tech_environment/test_contact_pads_native.py -- --reopen --out NEW_PAD_TEST
```

**Limit:** Explicit contact intent and current evaluated vertex indices are input, not inferred. Topology-changing modifiers can invalidate them; time-dependent and render-only evaluation, nonplanar soles, friction, compressible soil, center of mass, optical shadow credibility, and collision outside declared pads are not certified.

**Actionable Astra 6.3 question:** Can you author a criterion for distinguishing isolated risky rocking from intentional compliant contact? Use a fixed admissible pose, declared masses and support patches, material deformation limits, and a withheld sloped fixture with off-center load. Compare pose-preserving rigid evidence against a deformation-aware approach. Show which distinctions survive matched low-angle physical and optical inspection, and report any absent measurements rather than inferring contact quality from darkness.
