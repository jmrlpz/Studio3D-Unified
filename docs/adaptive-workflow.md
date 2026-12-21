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
engine; an unavailable explicit engine must be reported rather than silently
claimed or substituted.

- Read `manifest.json` first: route, capability reasons, preview/evidence
  statuses, proposal or explicit skip, and accepted state. Its relative
  pointers lead to actual evidence within the run folder.
- On the supported bench path, `scene.json` is an editable source using the
  existing Scene.v1 format (metres, Z-up in source). It is the intentionally
  floating development baseline. The proposal moves only the upright about
  3 mm downward; it does **not** mean the correction was applied or accepted.
  Maintain contact integrity and keep protected base, stage, camera and lights
  unchanged. Use separate new directories for future derivatives.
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
STUDIO3D_REQUIRE_ADAPTIVE=1 python -B -m unittest discover -s tests -p test_adaptive_workflow.py -v
```

The second command requires the registered CLI and will not silently skip a
missing integration. It checks both supported and unfamiliar briefs,
source/hash reopening, unadopted correction, path scoping, dry run and reuse
refusal. In an independently provisioned hardware test, set
`STUDIO3D_ADAPTIVE_EXPECT_HARDWARE_BACKEND` to the exact expected observed label;
otherwise that optional hardware assertion reports a skip. A passed default
suite is not a hardware, install, or artistic certification.

`python -B tools/local_resources.py` checks the documented offline cache and
optional local assets before any fresh offline install. Running from a prepared
environment is separate from verifying `setup.sh --offline` or
`Setup.ps1 -Offline` on a fresh checkout. No missing cache justifies downloading
unexpected packages, changing origins, or calling installation a pass.

The [evaluation protocol](adaptive-evaluation.md) separates engineering
acceptance from future blinded user/model benefit claims.
