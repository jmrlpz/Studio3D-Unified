# Adaptive production: local workflow and acceptance

Use the existing Studio3D native path for unrestricted authoring. The adaptive
entry is an optional coordinator: it separates a user's intent from physical
facts, technical constraints and verification, declares what the session can
actually use, then routes to supported local stages. Unsupported briefs get a
native plan, not a fabricated match. This slice demonstrates one constrained
fixture; it is not a general reconstruction engine or a model-quality claim.

## Try the public development fixture

From the provisioned checkout, with its CPython 3.13 environment (see
[portability](PORTABILITY.md)), put this ordinary-language brief in a new
`brief.txt`:

> Make a bench inspection stand for a small clockmaker’s workshop. Keep its
> brushed brass upright fixed to a dark timber base; show the joint clearly in
> an interactive tabletop review.

```sh
python -B -m studio3d identity --json
python -B -m studio3d adaptive --brief brief.txt --out Bench-First --json
```

Choose a **new** output folder. `--dry-run` does not write. With no
`--profile FILE`, model capabilities are unknown. A local profile is a
declaration, not a renderer test. `--clip FILE` supplies motion evidence in
place of preview evidence; seeing decoded frames does not establish that a
model can watch a clip. `--engine auto|three|blender` records the requested
engine; an unavailable explicit engine is reported, not silently substituted.
Auto may try the bounded Blender CPU path if Three.js did not render. Its
receipt records both attempts and makes the observed backend distinct from
the requested route. Neither profile declarations nor a scene graph prove
that a backend drew an image.

- Read `manifest.json` first: route, capability reasons, preview/evidence
  statuses, proposal or explicit skip, and accepted state. Its relative
  pointers lead to actual evidence within the run folder.
- On the supported bench path, `scene.json` is an editable source using the
  existing Scene.v1 format (metres, Z-up in source). It is the intentionally
  floating development baseline. The proposal moves only the upright about
  3 mm downward; by default it is a proposal only. `--apply-scoped` authorizes
  a separately saved `candidate/` source, never promotion or replacement. The
  original `scene.json` and its hash remain the rollback reference. Reopen
  that original to undo the candidate; no action on the accepted state is
  required. Candidate evidence must show that only upright Z changed, not the
  base, stage, camera, lights or protected materials. A scoped run can save a
  useful Scene.v1 candidate and still report `partial` if the required preview
  or native witness was unavailable. Read `status_details` and the individual
  stage reasons; partial does not mean the candidate was promoted.
- A `diagnostic` preview is a labeled schematic, not live renderer proof.
  `unavailable` is also distinct from a rendered artifact. For any reported
  visible render, record the measured backend, renderer/build identity and
  asset hashes; software readback cannot prove hardware performance. Do not
  infer artistry, physical correctness or loop quality from backend success.
- On an unfamiliar request, `planning_only` with the native route means no
  supported generated Scene.v1 was claimed. See [native production](native-first.md)
  for editable work and reversible inspection. Legacy `assist`, `compose`,
  `play`, `native` and `rollback` still use their own existing contracts.

## Verification and reproducibility

```sh
python -B -m unittest discover -s tests -v
STUDIO3D_REQUIRE_ADAPTIVE=1 STUDIO3D_REQUIRE_SCOPED=1 python -B -m unittest discover -s tests -p test_adaptive_workflow.py -v
```

The second command requires the registered CLI and will not silently skip a
missing integration. It checks both supported and unfamiliar briefs,
source/hash reopening, unadopted correction, explicit-Three scoped candidate,
a stale-lens control rejection, dry run and reuse refusal. The fast bench
tests request Three explicitly to avoid launching Blender as a fallback.

A bounded Blender CPU acceptance test requires an explicit opt-in and
sequential render capacity. Use matching Blender/Node dependencies and run
from the provisioned checkout:

```sh
STUDIO3D_ADAPTIVE_RUN_CPU=1 STUDIO3D_REQUIRE_SCOPED=1 python -B -m unittest discover -s tests -p test_adaptive_workflow.py -v
```

The pair uses `--engine blender --apply-scoped` on a temporary output. It
checks fresh-process readback, register-matched 256×192 controls, artifact
digests, protected native geometry/materials and before/after footprint
contact. A valid GLB does not prove localized runtime swap or a live browser
session. To verify software WebGL2 with a configured browser, set
`STUDIO3D_ADAPTIVE_REQUIRE_WEBGL2=1`; this requires both captured views with
framebuffer readback, not merely a canvas or driver label. In an independently
provisioned hardware test, set `STUDIO3D_ADAPTIVE_EXPECT_HARDWARE_BACKEND` to the
exact expected observed label. A backend label alone cannot pass that
assertion; it requires affirmative hardware proof. A passed default suite is
not hardware, installation, or artistic certification.

`python -B tools/local_resources.py` checks the documented offline cache and
optional local assets before any fresh offline install. Running from a prepared
environment is separate from verifying `setup.sh --offline` or
`Setup.ps1 -Offline` on a fresh checkout. No missing cache justifies downloading
unexpected packages, changing origins, or calling installation a pass.
Cloud CPU/SwiftShader smoke does not validate Windows Blender 5.2 or native
RTX acceleration. A cloud-only extracted browser used via
`STUDIO3D_CHROME` is a host tool setup, not a bundled runtime or an added
npm dependency.

See [coverage and limits](adaptive-coverage.md) for what was measured versus
what still requires a live renderer, a clean install or a human review.

The [evaluation protocol](adaptive-evaluation.md) separates engineering
acceptance from future blinded user/model benefit claims.
