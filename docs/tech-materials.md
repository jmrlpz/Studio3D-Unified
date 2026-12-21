# Does the roughness or the index of refraction need changing?

Use this tool when a **flat patch of one opaque, isotropic dielectric** has the wrong specular highlight and you can measure it at several known light and view angles. A single bright pixel cannot distinguish roughness from light size, exposure, base color or IOR. This test changes the angles, measures the light in every shot, and reserves separate shots to reject a bad correction. It is not an inverse-material solver for arbitrary photographs.

## Run the measured example

From the checkout using the Studio3D Python runtime (NumPy and jsonschema are already in its requirements):

~~~text
python -B -m studio3d.tech_materials fit examples/tech_materials/request.json --out projects/material-trial
~~~

Use a **new** output directory. The only output is `report.json`; no .blend or texture is modified. `status: accepted` selects the proposal; `held` preserves the initial settings and explains why. Both are valid completed diagnoses (exit 0); invalid input or a reused directory exits 2. Automation must inspect status, not infer acceptance from exit 0. In Python: `from studio3d.tech_materials import fit; report = fit(request_dict)`. The formal input contract is [tech-materials.v1.json](../schemas/tech-materials.v1.json). The pure handler does not take caller paths or run Blender.

## Make a meaningful measurement

1. Use a matte **Lambert** card of known linear reflectance (e.g. 0.18), coplanar with the material, the same size in each view and close enough to receive the same direct light. '18% grey' display RGB is not a physical reference. Subtract measured sensor black first. A glossy grey chip, clipped card, shadow, ambient bounce, spatially varying exposure or unequal local irradiance biases the estimate. Use a directional source of negligible angular size relative to the highlight.
2. Measure scene-linear RGB in unsaturated interiors. An HDR EXR is appropriate; a tone-mapped or sRGB screenshot, even if saved in EXR, is not. Set `clipped: true` if either patch saturates; those rows cannot contribute. Supply the unit vectors from the surface toward the light and camera in the same local frame (+Z is surface normal). Angles closer than ~5.7° to the horizon are unsupported. Camera, normals, geometry, material scale and source size are measured inputs, not unknowns solved here.
3. Start with at least four useful training shots **and two genuinely different withheld angular configurations**. Include a peak, a shoulder and an off-highlight return, and repeat at a more oblique angle. Rotating the whole rig about the normal or exchanging light/view does not yield a new isotropic control. The fixture uses six training and three control shots. Decide the controls before measuring. Don't tune against a failed control and continue calling it withheld.
4. Estimate an error allowance using independent repeated captures. In calibrated units each component is `y = card_reflectance * target_rgb / card_rgb` (corresponding channels, possibly >1 on a specular peak). Per-component tolerance is `absolute + relative*y`. The example uses a **declared tolerance**, not an empirically measured sensor noise distribution. An artificially loose value can hide a material error; an artificially tight one can reject an otherwise useful approximation.
5. Read both proposal and selected fields. If angular responses are not separately identifiable, acquire stronger angle diversity and verify swatch normals and card placement. If training fits but the withheld response fails, inspect those patches, clipping and light size before assuming another roughness change is warranted. For an accepted fit, put the three settings in an **unlinked duplicate** of the native material, re-render under the original and new lights and inspect contact, texture scale, normal maps and appearance in context. Keep the original.

## Apply to an existing editable material in a staged Blender scene

Open a trusted copy with automatic scripts disabled, not the live .blend. Explicitly choose its material datablock. The edit applies to **all users of that datablock**; if only particular objects should change, duplicate the material and reassign those slots first. A fresh staged scene does not need a new swatch. Inside Blender (with the Studio3D source available on its Python import path):

~~~python
from studio3d.tech_materials import apply_principled, restore_principled

# material: explicit local bpy.types.Material, report: trusted fit report dict
evidence = apply_principled(material, report)
# Save to a NEW derivative filename, not over the original.
# Later, on that same material, before any further edits:
# restore_principled(material, evidence)
~~~

The helper accepts only an accepted report with the selected candidate and matching initial color/IOR/roughness. The default comparison is a stale-scene guard; only a supervising caller that has independently verified the baseline should use `expected_initial=False`. Exactly three unlinked sockets change. Base Color alpha, other inputs and links are preserved. The active surface must be a single direct, unmuted Principled in GGX mode with neutral dielectric controls. Linked edited sockets, non-neutral optical controls, linked active volume/displacement, animations/drivers, external or overridden data, and inaccessible sockets are rejected before edits. Unsupported shaders should be reviewed separately, not simplified automatically. The helper never loads, saves, bakes or renders. Record the returned before/after numbers and keep the source file. Restoration checks the named material/node and the after-state; if a guarded edit fails after writing begins, the helper attempts to restore the exact in-memory values and explicitly flags a failure to restore.

Optional no-render native check (after running the measured example):

~~~text
blender -b --factory-startup --disable-autoexec -t 2 --python-exit-code 3 -P examples/tech_materials/native_apply_check.py -- projects/material-trial/report.json projects/material-apply
~~~

Verified on Blender 5.2.2: the staged file reopens with selected values, a preserved inactive input link and original alpha, and the source hash is unchanged. Held reports, links at edited sockets, metallic shaders, and stale baseline/rollback are vetoed. The exact initial socket values can be restored. No external files or scene-render engine changes are necessary.


## What the solver does and what the numbers mean

The calibrated quantity is approximately π times the BRDF. We use external exact unpolarized dielectric Fresnel (air to material), isotropic single-scatter GGX with separable Smith masking and perceptual roughness squared only once, plus Lambert diffuse attenuated by interface transmission on both directions. This is a **surrogate**, not an exact implementation of Cycles Principled, multiple scattering, Oren–Nayar, or a glTF exporter. RGB base is bounded [0,1]; roughness [.10,.95]; IOR [1.08,2.25]. It does not fit metals, coats, anisotropy, subsurface, glass, transmission or spatially varying textures. No scale-dependent texture or global scene edits are inferred.

At each roughness/IOR pair the three linear color coefficients are fitted by bounded weighted least squares. A 52×66 global grid is refined locally on a 41×41 grid. Training alone sets the candidate and support diagnostics. For roughness and IOR the sampled support contains profiles with squared RMS up to best squared RMS + 1; bounds are padded by a coarse grid cell. The color range covers only the profiled color solutions, **not** the range under independent color perturbations. None of these are statistical confidence intervals. A five-column scaled Jacobian reports singular values and an effective rank; an almost singular fit is vetoed.

Promotion requires training RMS improvement >1 repeat unit and withheld improvement >0.5, final RMS ≤3 on both partitions, no single withheld shot worsening by >1 unit, no near-boundary nonlinear fit, a resolved roughness range ≤.15 and IOR range ≤.35, and separate parameter responses in training. These guardrails are conservative engineering thresholds, not physical constants. Raw calibrated MAE is reported separately from weighted RMS. A failure returns the original material, not a compromise tuned using the withheld shots.

## Native reproduction (optional, CPU only)

The small JSON fixture is a capture **from a different forward implementation**, Blender Cycles Principled BSDF + a separate true diffuse reference patch. The inverse fitter does not import the generator, target values, Blender or any image API. To regenerate and independently check the selected material on the same rig:

~~~text
blender -b --factory-startup --disable-autoexec -t 2 --python-exit-code 3 -P examples/tech_materials/cycles_fixture.py -- capture projects/material-target
python -B -m studio3d.tech_materials fit projects/material-target/request.json --out projects/material-fit
blender -b --factory-startup --disable-autoexec -t 2 --python-exit-code 3 -P examples/tech_materials/cycles_fixture.py -- verify projects/material-native --request projects/material-target/request.json --report projects/material-fit/report.json
~~~

All three directories must be new. Each stage can run separately. Capture/verify use two CPU threads, a black world, directional sun, orthographic 64×32 camera, four samples, 32-bit linear EXR, and two patches measured in 4×4 interiors. The target, initial and selected scenes are editable `swatches.blend` files; the native verifier writes independent EXRs for every angle, not images synthesized by the fitted model. The verifier is for the bundled fixed rig only. It does not certify arbitrary production materials.

Observed with Blender 5.2.2 LTS, target roughness .42, IOR 1.48, linear base RGB [.23,.12,.055]:

| Fresh native re-render | Initial | Selected |
| --- | ---: | ---: |
| Roughness | .68000 | .41917 |
| IOR | 1.2800 | 1.4769 |
| Calibrated RGB MAE, 6 training lights/views | .581571 | .006875 |
| Calibrated RGB MAE, 3 withheld lights/views | .218634 | .004900 |

Selected base [.24016,.12555,.05783] remains lighter than the authored base. The fitted surrogate itself predicts a lower withheld MAE (.000822); **the independent native result is .004900**. The support was [.38875,.45000] for roughness and [1.413,1.566] for IOR. Replacing the last withheld sample with the same angle from the *initial* native material, as a deliberate misregistration test, vetoed the otherwise unchanged candidate. These are synthetic controlled swatch results, not measured production performance, a blind benchmark, or evidence of photorealism.

Run regression tests with `python -B -m unittest discover -s tests -p test_tech_materials.py -v`.
