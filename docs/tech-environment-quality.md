# Environmental quality development: forest hollow

Starting reference `c876d30`; no final validation subject seen. This is an attributable same-agent quality experiment, not a claim about whole-toolkit or model rankings.

## Why the stronger native scene still looked synthetic

The archived stone-span native scene (scene SHA-256 `665bf1cb19897ef55a15520b6b06c0b394cf0cdd638380e48ee3055054cd5fda`, author script `0ff357a123d3bac088bffbb72b8a40c49b66e50205a984b3c0fc38d79298e723`) was opened with auto-execution disabled. Each immediate bank had 14,705 vertices; the alder/bracken mesh had 2,114,969. The author used real stepped bank depth, root-derived placement, actual mineral flakes, soil variation and a native look at the close camera, rather than treating uniform rock/moss count as a visual success. Matched and close views still reveal repeated far-bank texture, flat polygonal foreground leaves and stock-looking riffles. The archived holdout was obstructed as described in the separate published diagnostic. More blade geometry or a knowledge-heavy skill alone cannot make distribution locally believable.

The two historical high-quality AB contact crops under `controller/AB/review` (SHA-256 `24f15c8e04aab71e93c98e33b620d1f5a5c7d96c2fe50b3ebaefde18ed962a43` and `d254eee41e871f61f1c7e11dd136c6cbf1d94f617746a66fa530cb57154e9a91`) gave a transferable cue: irregular near-contact silhouettes and local occlusion tied to an actual support read more convincingly than uniform darkness. The historical images alone do not establish shader operations, tool choice, or equal authoring time; authorship was not independently reconstructed from pixels. No archive code or frozen project modifications.

## Controlled comparisons

New specimen: a chipped forest-floor depression, low slate-like outcrop, dry curled leaf litter, live moss, and irregular small decaying fragments. All three primary variants start from the same native axes, 12 modeled and veined leaves, five moss meshes, 144 leaf / 160 moss instance targets, terrain, stone, duff, existing keepout and grounding constraints, light, exposure and cameras. No external texture or paid asset. Adult-at-scale foothold and density are not inferred automatically. A second layout changes terrain slope, outcrop pose/position and minor gravel as a layout transfer in the same ecological family, not a claim about another biome.

| Arm | The one difference |
|---|---|
| Native A | Native evaluated terrain and same realistic reusable assets, seeded direct XY scattering. Rock-footprint proxies and local signed-contact checks already active, so this is not a flat origin-snap strawman. No field weights steer placements. |
| Placed B | Author a few anisotropic influences beside selected footings and leaf drifts, coherently break up and overlap those masks. Both instance counts and individual variation remain. A low background weight preserves occasional outliers. |
| Coupled C | B plus the same authored moss influence drives a smooth native soil tint and roughness response. Exactly the same B instances and poses. It is an artistic moisture hypothesis, not measured hydrology or ecological proof. |

### Visible findings

- **A  B, from actual matched images:** A distributes small moss clumps and individual leaves almost evenly across the exposed soil. B lets more lower center soil show through, draws an irregular sideways trail approaching the left foot and collects leaf/moss clusters below and to the right of the ledge. Intermixed mineral fragments show scale. The upper background is quieter. The same base mesh and lighting make these placement changes attributable.
- **B  C:** the green-gray bank material responds in clusters, without geometric/pose edits or sharp polygon borders. The effect is weaker than A  B, and looks too tidy where the strongest single attraction becomes a nearly circular halo. It is optional, not required for a good placement pass. Preserve a crop of this failure rather than forcing the coupling.
- **Limits:** Mid-sized leaves still have overly regular serrations, unfolded tips read stiff, foreground moss still reads in blade clumps rather than natural mats, and the wide shot can expose the modeled set edge. Contact is physically supported at declared sites but not certified whole-mesh for every leaf; prominent shadow gaps may be intentional edge curl or a defect worth a native close inspection. These are improved visual relationships, not photographic acceptance.
- Initial cheap preview lacked convincing soil fragments and the stone dominated the frame. Added native irregular duff, directional mineral traces, and widened the locked close camera. Then `hollow-02` **failed** the exact reopen gate: separate Blender processes returned differing background geometry hashes with the initial native noise implementation. Those attractive drafts are retained but not used as strict evidence. Explicit deterministic lattice shape noise resolved the divergence: `hollow-03` verified exact fixed geometry and B/C poses before rendering. A second observer saw more natural groupings but confirmed that central wave-like stripes, round lobes and the set edge still read as procedural. Never use the first previews or rejected attempt to attribute a gain.

The field affected layout rather than count: mean selected moss influence rose 0.101 to 0.248 primary and 0.098 to 0.238 on transfer. These are placement diagnostics, not photographic scores. Rejection sampling increased moss candidate trials from 195 to 2,564 in the primary run, so this is a bounded art control, not a throughput improvement. Fit broader/sparser fields before increasing a high-density budget.

## Workflow to reuse

1. Author a few grounded, asymmetrical prototypes with real local form and roughness. Compose/reopen the near inspection camera before committing dense distributions. Use the existing support and keepout tools only when such validation adds value.
2. Sketch support-relative microhabitats: one or two drawn corridors on the sheltered side, a contrasting patch of dry mineral bed, sparse broad fallback. `studio3d.tech_habitat_fields.Patch` and `habitat_weight` only supply native-ready scalar blending. Authored falloff, artist-supplied coherent breakup, seed and sparse background stay controllable; no hidden geometry/material/camera edits.
3. Inspect baked native distribution wide and close. Do not trade a perfectly seated, evenly tiled scene for a convincing one. Treat support geometry / distribution and tint response as distinct passes. Reuse the same field for modest pigment or roughness **only when** the two cues should correlate; break the link for drainage, species, moisture anisotropy, or age.
4. If its complexity limits performance, keep these static linked native transforms and lower vegetation density in peripheral zones. Use native sculpted displacement and licensed photographic/material references when close-up detail, bark/hydrology or nonplanar leaf geometry remain the controlling weakness. Blender MCP edit tests are handled in other lanes; the ecological guidance neither required nor benefited from installing another tool here.

**User entry, Blender 5.2.2 CPU (two threads):**
```powershell
blender --factory-startup --disable-autoexec --background --threads 2 --python-exit-code 1 --python examples/tech_environment/quality_ground.py -- --arm coupled --out NEW_FOLDER
```
Select `native` or `placed` for controls, `--quick` for a single inexpensive close preview, `--transfer` for the second layout. Saves actual editable `scene.blend` plus unlocked native camera images and metrics. Reopen verification:
```powershell
python -B -m unittest discover -s tests -p test_tech_habitat_fields.py -v
blender --factory-startup --disable-autoexec --background --threads 2 --python-exit-code 1 --python examples/tech_environment/verify_quality_ground.py -- --case EVIDENCE_CASE --out NEW_REPORT.json
```

Evidence under `Native-Surpassing-Quality/environment/hollow-03/`: editable individual variants; native primary wide, close and alternate and transfer wide/close; matched `primary-native-board.jpg` and `transfer-native-board.jpg`; native reopen signatures; command/output logs; measured render seconds and hashes. 480 x 320 Cycles, 8 denoised samples, AgX; no GPU. Human score, utilization telemetry and token telemetry unavailable. For fixed-time variants render from the exact saved derivative (`--geometry-only`, then `examples/tech_environment/render_quality_ground.py`), not newly authored copies.
