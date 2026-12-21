# Historical lighting: what the evidence supports

Read-only study at sealed source `74807b771d4b01fa885fd8767537a560d76984a3`. No old script, Blender submission, or model was executed. The only external study root examined was `private evaluation archive (not included)`. The numerical results and referenced implementation below are tracked in the sealed source tree, not produced during this study.

## Provenance and matched comparisons

`controller/Lighting/review/REVIEW.md` (SHA-256 `40483f92f842765a63039618d61ff992a6af1ee0157d361c14927c11ad2141b2`) explicitly separates fidelity from aesthetic preference. Each board's SHA-256 matched its `keys/<name>.json`. These are reference-plus-three-option resized **hero** boards, not raw plates, native-size crops, independent hold-out views or completed reviewer scores.

| Case | Controller board SHA-256 | Numerical record: C folder and `score.json` Git blob |
| --- | --- | --- |
| BarramundiFish | `311241360135e5463644b2f566c0063f145b6eaf6c6fc4be433874454d7be8de` | `b1537fae419af196` / `3eb7e64554a14083eef3bc4b0815690ceefb3a97` |
| Lantern | `071f9e7a77c59a67d439bd6d85d0c5affecbc11fca640ef9ec63bf939d4d49e8` | `ab0a82fe20f1b487` / `96d7f7df81ef246f10410cde91a84fef3aa40378` |
| SheenChair | `215a2258e230cfcd28b856644b9c4869e446a23cd6c870f52dacce955f037f0e` | `04d95a286ffe895c` / `93a246541830187c65f3ceb0026b922f5964412a` |
| WaterBottle | `6bace75dec0f48e0354640136c64513c732df8fd88c8956a9898928052632a73` | `c84bc9fd61fc8b42` / `111347de9a5c4b2510aebc75b965cd721df32d16` |

Read the twelve `audit/lighting/<case>/scored/<A|B|C>/<lock>/score.json` records plus their corresponding `job.json` and `plates.json` metadata. All 24 stored hero/control plate SHA-256 values matched the score records. Camera matrices, camera names, resolution, lens, frame, samples, renderer, device, display transform and exposure matched between arms within each case. `studio3d/studies.py` (blob `168c3a17c38a1d9083d5c12f518b20e7ed92dbaa`), `benchmarks/studies.json` (`d71c8646f1054a4c33f342a335ae7ecc63d96e0c`), `adapters/plates.py` (`86b6adc82965c0e483f87508a2835260e469b4c0`) and `studio3d/relight.py` (`6b89cf2560fe25373879dd8ca1689940fd21419d`) explain the task: all arms adjust only five fixed light energies. A sees a target and isolated-light boards, B adds proxy and skill guidance, C adds a numerical gain proposal. The recorded answers identify artifact digests, not independently verified effort or model identity.

| Case | A hero / hold-out masked MAE | B hero / hold-out | C hero / hold-out |
| --- | ---: | ---: | ---: |
| BarramundiFish | .533783 / .532466 | .506531 / .492605 | .001758 / .002278 |
| Lantern | .077085 / .070854 | .342334 / .254405 | .000909 / .001096 |
| SheenChair | .333076 / .374829 | .288544 / .334328 | .001548 / .001317 |
| WaterBottle | .266857 / .298374 | .171537 / .210399 | .000543 / .000501 |

These match a synthetic target rendered with the same cameras and materials: Standard display transform at each case's locked exposure, PNG input converted by `studio3d/imaging.py:rgb` to normalized display RGB, subject-mask mean absolute errors scored separately at hero and control. The fixture used 768-pixel-wide Cycles captures at 32 samples. The `clip` metric is the fraction of subject pixels with any encoded channel at or above 254/255. This is not a scene-linear HDR difference, a physically unique light solution, a pixel match in an independently graded beauty, or proof of realism or generalization. For instance, even the best WaterBottle score had 2.78% subject pixels clipped in hero display space and 3.05% in hold-out. The BarramundiFish C submission used Edge gain 1.77498 against a known 1.94, despite close rendered matches.

The boards show white loss of fish flank scales and the chair's seat detail in the brightest proposals, and overly broad bottle shoulder highlights in two proposals. The lower-error lantern image preserves the warm upright and dark side better than the visibly overfilled alternative. These are location-specific observables seen after access to mapping, not independent rankings, preferences, or evidence about what cropped features will survive a different tone transform. No completed blind visual rating or ungraded matched HDR pair was present in the assigned controller packet.

## Executable follow-up: guard a candidate, do not refit it

`studio3d.tech_light_evidence.guard_relight(...)` augments a caller's existing `relight` workflow. It makes no edits, does not tune gains, reads no paths and changes no existing CLI or study status. Supply in-memory, scene-linear RGB floats from locked raw renders: dark plate, named lamp-isolated plates, two independently seeded repeats of the same lit state, fitting mask, and target/before/after from a separate held-out view. Predeclare one or more protected masks with maximum absolute and maximum regression tolerances, all in linear RGB units.

- Compute signed response columns by subtracting the fixed dark plate. A normalized singular-value ratio exposes similarly shaped light responses. The smallest unnormalized mode must separately beat the RMS of the lit repeat difference divided by sqrt(2), times a declared multiplier. This prevents accepting a tiny, nearly noiseless-looking coefficient simply because a regularized fitter returned it. Use another registered fitting view or group indistinguishable lamps.
- Require independent held-out global improvement and require **each** protected crop to meet both its absolute error cap and permitted regression. An aggregate gain cannot average out a logo, luminaire, or trim failure. A pass is named `passed_evidence_only`, never artistic approval. View IDs and array shapes enforce the API contract, not native pose, actual radiometric transfer, seed independence, masks chosen before the trial or provenance. The caller must attest all of those and keep the grade separately. Float data copied from an 8-bit export will not make it HDR.

## Reproduce on a new native scene

~~~powershell
python -B -m unittest discover -s tests -p test_tech_light_evidence.py -v
blender -b --factory-startup --disable-autoexec -t 2 --python-exit-code 1 -P examples/tech_optics/light_evidence_probe.py -- .work/relay-optics-reproduction
~~~

This first-party synthetic instrument relay configures two real area emitters, a duplicate amber source and a narrow glare source. It uses separate perspective hero and reverse service-corner cameras. It renders ten 136 x 96 raw scene-linear OpenEXR plates on Blender 5.2.2 LTS Cycles CPU, 128 spp, two threads. A noisier 48 spp attempt was refused because its weakest observable mode did not clear the unchanged noise margin; the longer pass lowers measured repeat noise, not the margin.

The reference powers are 20 W amber and 65 W blue; the supplied candidate is a known-slightly-offset 20.2 W/64.8 W, **not** fitted on the test. The baseline powers are 82 W/13 W. The real captures produced:

- Held-out wide RGB MAE **.0872041 to .0003668**; 49-pixel status tile **.9237317 to .0043373** (maximum .05). The two normalized basis columns had condition 1.337 and weakest response mode .0426414 against noise-derived .0238917.
- Adding the localized 64 W spot still improved wide MAE to **.0063737**, but status-tile error regressed to **1.1779025**. The crop veto refused it.
- A separately rendered co-located duplicate amber emitter dropped the smallest response mode to **3.1e-16**. The candidate's images were unchanged and its scores remained good, but the distinct-lamp interpretation was refused.

Detailed measurements and raw plate SHA-256 are in `examples/tech_optics/light-evidence-validation.json`. Pose, light intensities, crop and seed schedule are constructed in `light_evidence_probe.py`; no historical assets or code were copied. Internal raw captures were retained separately from both source and final evidence.

## Review for Astra 6.3

1. Visually inspect matched ungraded highlight and shadow regions at original scale, independent of the graded beauty preference. Verify fixture pose and raw color before proposing exposure, lens, light and grading changes as separate causes.
2. Test region thresholds and response conditioning across repeat captures on a second engine/scene, distinguish under-observed from truly confounded sources, and judge whether to combine independent basis views. Do not turn a passing preset or one scalar into a delivery claim.
3. If acceptable for operators, expose a locked manifest of pose, crop, exposure, raw transfer, seed and source hashes for prospective adoption. Keep the old display-space replay and benchmark panel unchanged; independently review naturalness rather than auto-promoting a low-error gain.
