# Local material recovery from calibrated light plates

**Opt in only for a static, near-diffuse surface, a known camera, differently directed calibrated lamps and a neutral reference.** One ordinary photograph cannot identify diffuse reflectance, normals, roughness, metallicity and illumination simultaneously. For a single registered light change, the existing `recover` command's relative-light diagnostic remains appropriate. For measured BRDF observations use the existing material calibration operators. Do not input tone-mapped JPEGs, moving views, arbitrary screen shots or uncalibrated outdoor photos to this workflow.

## Capture → solve → inspect

Measure physical width and height. Use a leveled flat calibration tile coplanar with the specimen, away from shadows, with known **linear** RGB reflectance. Keep lens, exposure response, camera and the specimen fixed; switch one distant source at a time. Capture 6–12 RGB plates in the convention +X image right, +Y image up, +Z toward the camera. Directions are normalized surface-to-light vectors. Black offsets, stray ambient, camera movement, indirect light, specularity and unknown response matter. Record how registration was independently demonstrated. A caller-provided token is not a visual registration test. Use declared linear exposures encoded in standard sRGB PNG. Absolute reflectance is conditional on the calibration.

Make a JSON request in the same folder as the input images (see actual fixture builder `examples/production_materials/native_study.py`):

```json
{
  "encoding":"sRGB", "response":"linear-exposure-no-tone-map",
  "size_metres":[0.9375,0.9375],
  "registration":{"kind":"fixed-calibrated-rig","evidence":"Describe verified camera stability and measured geometry"},
  "roi":[16,16,272,272], "reference_box":[6,18,11,23],
  "neutral_reflectance_linear":[0.18,0.18,0.18],
  "frames":[{"image":"input-0.png","to_light":[0.6,0.0,0.8],"camera_token":"recorded-fixed-pose"}]
}
```

The one-frame snippet shows structure only. Supply at least six distinct calibrated directions. Boxes are integer left, top, right, bottom-exclusive and may not overlap. Use the local runtime with NumPy and Pillow:

```text
python -m studio3d.plate_material CAPTURE/capture.json --out NEW-FIT
python -m studio3d.plate_material CAPTURE/capture.json --out NEW-CONTROL --control-least-squares
```

The solver normalizes exposure/color per image using the tile; discards clipping; enumerates conditioned light triplets; selects a majority consistent under the diffuse cosine law; reports contradictory/inadequate evidence as unknown. A no-consensus case is **not** a good reason to paint the rejected area black. Use `supported.png` or an explicit prior. A high support count is no guarantee of truth: persistent shadow can be indistinguishable from dark pigmentation. Color is sRGB-encoded from scene-linear values, tangent normals are OpenGL +Y in non-color data, inlier counts are unsigned integers rather than display masks. The result deliberately does not infer roughness, height, SSS, IOR, metalness, or rear surfaces. Confirm held lights and views. Use balanced RAM limits and tile the *subject* ROI, retaining the original calibration box in the full frame.

## Native editable material / runtime interchange

From Blender, include the checkout on the process-local Python path. No network, MCP server, drivers or global addon installation required.

```python
from adapters.plate_material import build_plate_material
m = build_plate_material(fit_folder, name="Dry observed stone", roughness_prior=.78, uv_metres=True)
# Assign the returned new material deliberately. In this mode U and V are measured metres.
```

Normalized UVs (the default) map the entire captured patch to one UV repeat. Avoid stretching a 94 cm patch across an island. For UV-less **stationary, applied scale, metre-unit** mesh masters use native box projection. For runtime use a *copy* with stable oriented cubic face UVs and explicit tangents:

```python
from adapters.plate_runtime import build_projection_material, make_runtime_plate_derivative
native = build_projection_material(fit_folder, fresh_baked_png, mode='native-box-color')
# The blended BOX native shader deliberately has NO normal map: there is no single UV tangent frame.
# Make a separate mesh for runtime; the original geometry/UVs are not changed.
lod_mesh = make_runtime_plate_derivative(master_mesh, measured_patch_metres)
runtime = build_projection_material(fit_folder, different_fresh_png, mode='runtime-uv')
# Assign runtime to lod_mesh. Export GLB selecting ONLY the authored derivative, export_tangents=True.
```

Native box blend and triangulated runtime UVs are **different mappings**, not visually identical. Major projection-axis seams may need authored UVs; large areas may need more measured surface patches to avoid repetition. Assigned roughness, fallback color and dielectric behavior are authored priors. No universal stone/geology classifier or photorealism verdict. Native BOX is not glTF shading. The runtime binding packs color/normal PNGs and exports standard PBR; inspect specific asset views. The ordinary calibrated material retains its editable certainty mask in its graph. Runtime derivatives use a declared fallback texture for unsupported pixels.

## Evidence and limits

The independent production evidence lives under `Studio3D-Benchmarks/Perceptual-Production-Evaluation/materials`. Both before/after controls and experiments with negative outcomes have been kept. Example fixtures are offline once capture inputs exist; source download optional. See `examples/production_materials/` for real Blender capture, native/grazing/quarter comparisons, editable native trial and independent GLB readback. Do not distribute or alter independent model-evaluation packages.

The study uses **Rock Face**, Greg Zaal and Dario Barresi ([asset](https://polyhaven.com/a/rock_face)), and **Seaside Rock**, Dimitrios Savva ([asset](https://polyhaven.com/a/seaside_rock)), under [CC0](https://polyhaven.com/license). Photographic texture/normal maps were cropped, resampled, re-illuminated in Cycles and deliberately shadowed to generate a controlled benchmark. They are not eight field photographs. Real multi-light photographs were tested **separately** using Seokjun Choi et al.’s [Display Inverse Rendering Dataset](https://huggingface.co/datasets/SeokjunChoi/display-inverse-rendering-dataset), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/); directions, per-light normalization and scanner normals were used to evaluate errors. Ground truth never enters fitting. See the per-subject score and source hashes. Do not treat simulated material success as blanket real-object validation.

