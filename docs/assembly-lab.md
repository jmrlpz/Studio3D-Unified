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

## Public entry points

From the provisioned checkout, choose a local UTF-8 brief or explicit
Assembly.v1 JSON sidecar. Choose a **new** output directory for each
invocation, including the dry run. Do not overwrite the authored source or a
previous stage.

```sh
python -B -m studio3d assembly --brief brief.txt --out Tray-plan --dry-run --json
python -B -m studio3d assembly --spec assembly-spec.json --out Tray-mesh --mesh-only --json
python -B -m studio3d assembly --brief brief.txt --out Tray-captures --json
```

The dry run previews the validated scope and writes nothing. An unsupported
brief can return `planning_only` as a native handoff; no replacement tray
is generated. An explicit metric spec avoids asking the planner to infer
dimensions and camera poses. Check the active checkout and local Blender
prerequisites rather than relying on a global environment.

A normal run archives `manifest.json`; read the top-level status and the
actual `native/` stage before opening a derivative. `geometry_verified`
means the editable source reopened and bounded engineering/capture checks
passed. `editable_unrendered` is mesh-only, not rendered delivery.
`partial` and `blocked` preserve limitations and do not indicate acceptance.
The output may return process exit 0 for a truthful planning/partial
receipt; inspect that status. Unsafe or invalid input and existing output
paths are refused. The experimental finish is not a public mode or a default.

For a supported run, `assembly-spec.json` is the validated sidecar and
`native/receipt.json` binds the stage's actual artifacts and measurements.
Protected cameras/stage/light and the original input are still authoritative.
A verified derivative never overwrites the previous one: to return to it,
reopen the saved prior source by its path and digest, without copying new
files over it. Artistic review remains pending even when engineering checks
pass.

No-render acceptance:

```sh
STUDIO3D_REQUIRE_ASSEMBLY_PLAN=1 STUDIO3D_REQUIRE_ASSEMBLY_CLI=1 \
  python -B -m unittest discover -s tests -p test_assembly_flow.py -v
```

These tests exercise finite receipts, no-write dry runs, no overwrite, native
handoff and deliberate missing Blender without actually starting a renderer.
To independently check a previously rendered public result, set
`STUDIO3D_ASSEMBLY_ARCHIVE` to its existing directory; the opt-in test reads
the manifest, hashes and actual saved captures, without rerendering.

## Optional scoop lift-cue trial

Ordinary `assembly` commands still produce the original scoop. The optional
native lab experiment `scoop_pinchtab` adds one small rounded feature **inside**
the bowl. It does not enlarge the scoop, retune the look, edit the tray or
nest, or raise the rim. It is deliberately a named experiment in the native
API, not a default, an inferred intent, or a public CLI flag. A too-shallow
or narrow insert can be refused instead of approximated.

From the provisioned **trial** checkout only, with a local validated tray
sidecar and a free native rendering slot, an operator can create fresh
matched outputs programmatically:

```python
from pathlib import Path
from studio3d.assembly_native import build_native

spec = Path("assembly-spec.json").resolve(strict=True)
for experiment, name in (("control", "Scoop-control"), ("scoop_pinchtab", "Scoop-trial")):
    out = Path(name).resolve()
    out.mkdir(exist_ok=False)
    result = build_native(spec, out, experiment=experiment, include_empty=True)
    print(result["status"], result["reason"], result.get("artifacts", {}))
```

Do not run another renderer concurrently. Both seated camera captures and
the same-camera empty-well image use locked settings. The empty image only
hides the scoop during capture; the archived editable source remains
seated. Check the original spec and source hashes, actual native artifact
receipt, same outer envelope and clearances, closed connected evaluated
scoop, and the measured tip margin of at least 0.5 mm below the original
rim. Seated and sampled lift poses are discrete checks, not continuous
collision certification. An artificial pad witness, if recorded, does not
establish actual hand access, comfort, extraction forces or material strength.

Use the ungraded before/after board to decide if the lift cue reads under
ordinary views. Engineering eligibility is separate from that decision.
Rollback requires no edit: reopen the saved control `.blend` by path and
hash and do not overwrite or promote either derivative automatically.

## Moving-gauge access check

The bowl's static clearance is not proof that anything can enter from above.
The access lab locks two identical rounded flat-jaw gauges, their intended
opposed approach, near-face stops and sample interval *before* inspecting
the result. It checks a descent from above the rim, a symmetric close,
and, when recorded, the reverse poses. The gauges are repeatable engineering
shapes, not fingers. A result cannot establish comfort, grip force, actual
finger access, or clearance between all sampled positions.

Keep the previously verified seated scoop, original fixture bytes and
observer settings. Require actual evaluated pad/solid intersection checks
with the stated containment coverage, rather than only a plan, a static
disc proxy, or an image. Note the first blocked phase, opposing side,
solid ID, sample position and any available clearance witness. Lock one
baseline before considering relief. If the control clears, no cut is
justified. If the obstruction cannot be isolated to an allowed rim
region, the seat/face margin is too small, or the proof is incomplete,
retain the old source rather than shrinking pads or changing the test path.

A possible authorized local cut must be a separate editable derivative
with the same registered approach test. Check the protected stage, window,
cameras, outer boundary, support and remaining wells; confirm the seated
fit and existing sampled removal check again. No new look render is needed
if a geometry gate blocks the trial. Do not promote a trial automatically,
or call an analytic-only result a native clear path.

The ordinary assembly CLI does not run this gauge experiment. In a
checkout that contains the access lab, the following trusted operator
invocation compiles the fixed plan without rendering, then optionally runs
one mesh-only witness in a new folder:

```python
import json
from pathlib import Path
from studio3d.assembly_access import plan_access
from studio3d.assembly_native import build_native

spec = Path("assembly-spec.json").resolve(strict=True)
plan = plan_access(json.loads(spec.read_text(encoding="utf-8")))
print(plan["policy_sha256"], plan["section_preflight"])  # no Blender
# Stop here if the preregistered section cannot admit the fixed pads.
out = Path("Scoop-access-probe").resolve()
out.mkdir(exist_ok=False)
result = build_native(spec, out, render=False, experiment="scoop_access_probe")
print(result["status"], result.get("access"), result.get("artifacts", {}))
```

Only a coordinated native slot should run the second step. A successful
source build or reopen can still contain a **blocked** approach; inspect the
nested access result and actual `measurements.json`. No beauty frames are
expected in this stage. Use the archived comparison's read-only audit when
reviewing a completed run instead of repeating the native jobs. Keep the
original spec, prior source and all negative evidence. Open the previously
accepted seated source by its saved path and hash to roll back, never by
overwriting the derivative.

## Fair comparison

Keep shared inputs and renderer/device, base/stage/light, view settings,
resolution, seed, time allotment and acceptance thresholds the same.
Record setup/import, first useful preview, earliest saved *same-target*
technical pass and final delivery separately. Count attempts, retries,
renders, adopted operators, manual edits, human interventions and observed
resource usage. Wall time starts at brief/input release and includes the
corresponding setup, wait, correction and export time. Do not infer tokens
from minutes. Check both locked views and the scoped empty state. Freeze
inputs and acceptance criteria first; if using a separately held view for
transfer, compare it after the source freeze without tuning on it.

Technical gates are binary and separate from human art review. For a later
equivalent-quality claim, evaluate both anonymized cases on 0–5 scales for
shape/physical fit, ceramic versus celadon appearance, and matched-view
recess legibility/composition. Use equal weights, fixed 0 (unusable),
3 (readable with visible deficiencies) and 5 (meets all predeclared targets)
anchors and a separately documented opinion for motion/interaction only
when actually tested. Both must satisfy every critical gate and reach a
predeclared common human target (default mean ≥4, no dimension <3; candidate
deficit ≤0.5/5). Do not require all pixels to stay equal: local material
changes can cause genuine indirect lighting. Flag unexplained shifts and
missing controls, and never infer artistry from a clipping count, a mesh
check or a brightness change alone.

Measure time savings only when both arms reach the **same** predeclared
technical and visual requirements. An approximate 50% effort target is an
experiment ceiling, not an observed improvement. An unsupported request,
an out-of-budget failure, a manual scene under different controls or a
technical proxy without a comparable art verdict cannot establish savings.
Keep participant packets unlaunched and retain controls/negative outcomes.

## Production reference: construction before surface finish

The public [Deep Orbit production directive and targets](https://github.com/Freesoul1982/deep-orbit-ghost-fleet-prompt/tree/43c434edcc201b79e688872ce6c24eb4d242b877) illustrate why a removable part should survive ordinary viewing and be verifiable in place and removed. The Studio3D implementation takes the method, not the design: use a dimensioned cavity and separate editable part, check the contact and sampled extraction before finishing, and keep an unchanged observer and light for the seated/empty and finish comparisons. Export byte-bound native evidence and keep any correction separate from the stronger prior pass.

Scale, reverse-angle and material-response checks are reusable; interactive motion, large-scale environments, and GPU-specific performance were not exercised here. The published reference does not contain comparative production timings. Treat a 50% reduction in time or resources as a future test target at equivalent quality, not an estimate based on reference images.
