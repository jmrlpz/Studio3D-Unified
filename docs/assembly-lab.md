# Curved assembly lab

This optional lab starts with a bounded editable object: a 180 mm porcelain
seed-sorting tray, five offset kidney-shaped recesses and a separate celadon
scoop. It explores when a structured operator helps, not whether a fixture
looks like every reference or whether a model is generally stronger. The
training brief is reconstructed; neither the earlier artist-authored tray nor
the broader cinematic references are matched performance controls.

## Scope and protection

- The assembly is defined by its own versioned metric sidecar, in right-handed
  Z-up. The existing `Scene.v1`, `adaptive`, `compose` and native authoring
  paths are separate and unchanged. Ordinary requests outside this scope go
  to native authoring, without a substituted tray.
- Keep the tray and scoop as separate editable meshes, with stable IDs.
  Preserve the stage, broad window light, eye-level hero and overhead
  alternate; test an empty-nest state with those elements locked.
- The input spec declares which dimensions came from the request and which
  are assumptions. Conservative layout rejection is appropriate for overlap,
  implausible clearance, impossible depths or invalid metrics. A passing spec
  is not proof that the Blender geometry reopened or that any image rendered.
- Check actual depth and wall thickness around the concavity, continuous rim,
  stable support proxy, topology and fitted footprint. Report the tested
  insertion poses and precision, not blanket collision clearance. A flat
  support plane is not a physical rocking simulation. Source identity,
  locked captures, and a protected empty-well state are distinct checks.
- Inspect both locked images for believable table scale, real recess falloff,
  a broad window response, glaze versus unglazed ceramic, and the scoop
  silhouette. Technical validity does not decide artistic acceptance.

## First checks

From the provisioned source checkout:

```sh
python -B -m studio3d adaptive --help
python -B -m unittest discover -s tests -p test_assembly_flow.py -v
```

The integration tests cover the existing no-write adaptive handoff, pure
assembly planning/spec validation when the planner is present, and refusal of
invalid input. In an integrated assembly candidate, set
`STUDIO3D_REQUIRE_ASSEMBLY_PLAN=1` so missing planner source is a failure,
not a skip. These shipping-safe smoke tests do not start Blender. The new
assembly is not yet offered as a public CLI in this first checkpoint. Use
the runtime's native build evidence only when the editable source and actual
capture artifacts are available. Label diagnostic, missing and partial
stages explicitly.

## Fair comparison

Keep shared inputs and renderer/device, base/stage/light, view settings,
resolution, seed, time allotment and acceptance thresholds the same.
Record setup, first useful preview, first *same-target* technical pass and
final delivery separately; count attempts, retries, renders, operator
adoptions, human intervention and any observed resource usage. Do not infer
tokens from minutes. Check the protected base and both views before
comparing appearance. Use a separate frozen view for final transfer where
available; do not tune on it.

Measure time savings only when both arms reach the **same** predeclared
technical and visual requirements. An approximate 50% effort target is an
experiment ceiling, not an observed improvement. An unsupported request,
an out-of-budget failure, a manual scene under different controls or a
technical proxy without a comparable art verdict cannot establish savings.
Keep participant packets unlaunched and retain controls/negative outcomes.
