# Forgotten Airlock: production postmortem

Both runs used one Astra 6.2 Ultra worker, the same source brief and photo targets,
the same Windows/RTX host and a 20-minute ceiling. The native run sealed at
19m07s; the assisted run sealed at 17m40s. Both produced a launchable first-person
build and rated their own imagery around 3/5. Those are unblinded author scores,
not a quality tie or a time-to-quality gain. The completed builds differ in
camera field of view (61° vs 59°), renderer (native WebGPU vs assisted WebGL2),
exposure (.87 vs 1.04), lighting and art decisions. A standalone assisted WebGPU
diagnostic was not the renderer of the assisted final frames.

## What the production history shows

| Stage | Native draft lineage | Assisted draft lineage | Transferable conclusion |
|---|---|---|---|
| Boot and first playable | `17a35d9` built a lit traversable chamber and working door. | `49ee762` established asset families and `d57648c` got a playable chamber earlier. Canonical adaptive execution returned `planning_only`. | The ceiling was not bootstrapping 3D or basic locomotion; useful assistance needs to reach visible craft without requiring a full scene generator. |
| Depth and material | `0703cc0` changed actual port recess geometry, masked wear and chamber reflection; `09ec469` replaced a puffy textile with a UV-authored Blender master and built punched tread. | `bcc8cb2` added real recesses, fitted panel, original Blender cargo and bespoke PBR. Cargo export kept positions/normals but rebuilt UVs per triangle in `src/details.js`, risking weave discontinuities under motion; this is an implementation risk, not proven as a decisive visible loss. | Keep artist-authored UVs, separate data channels, and diagnose surface behavior under a camera move. Don't treat a normal or reflective coating as construction depth. |
| Manufactured shape | `1826d78:src/optics.js` formed an eight-section die transition with a changing outer silhouette and bore. The translating leaf entered a real travel pocket. | `d57648c:src/world.js` stacked extrusions and tori around the opening; later `src/finish.js` layered elements rather than forming a continuous section. Still actual geometry, but the visible construction reads differently. | Sketch the part in section first; build the flange, shoulder, reveal and throat from shared contours, then verify the grazing silhouette. A bevel on each piece doesn't fix unrelated layers. |
| Causal surface detail | Native surface maps combined material-specific noise, wear interrupted near edges, floor traffic and local polish. | Assisted `tools/refine_pbr.py` also authored irregular edge loss, traffic roughness and material families. Normalized tile reuse and color-only overlays in `src/finish.js` still yielded conspicuously repeated wear and disconnected finish cues. | The missing tool was not “PBR.” An editable metric location with correlated color, roughness, metalness and relief can carry where and why materials change from art direction into actual maps. |
| Corrective selection | Changed source construction first and kept raw frames plus the improved camera capture take. | Matched region comparison caught a control-record shape mismatch and supported rejecting a brighter but flatter pass. Continuity identified moments to inspect, not faults automatically. | Protect the earlier option, change the part or light deliberately, and look from a second angle. The assisted inspection utilities were demonstrably useful but happened after the agent still had to author all assets. |

## Root causes, separated

- **Missing bridge into production:** the adaptive production example only builds
  its tightly bounded bench case. The existing assembly is a recessed tray
  builder. Its native fallback is correct here, but supplies no executable
  compound shape or location-aware finish in the general workflow.
- **Capability existed but was not readily reusable:** `shellcraft.angular_shell`
  already assembles annular topology; examples already show turned and faceted
  objects. The interface wasn't exposed as a practical section-driven modern
  hard-surface component. Legacy material examples have asset-specific masks;
  measured finish/ORM tools primarily fit, check, or repair an existing graph.
  The addition here is metric authoring into standard maps, not the first
  material, loft or wear method in the repository.
- **Discoverability and overhead:** adaptive/native-first pointed correctly to
  standard native authoring but didn't hand the worker usable inputs for these
  weaknesses. Recorded identity/routing/brief calls consumed about 1.57 seconds,
  with continuity about 3.47 seconds; there is no evidence that tool call time
  caused the visual shortfall. Separate project learning and integration effort
  wasn't instrumented well enough to attribute a loss.
- **Production choices and model limits:** the two agents chose substantially
  different layouts, camera/render paths and corrective priorities. Both could
  create original meshes, UV or procedural detail, and notice repetition. Neither
  had a reliable automatic route to the dimensional variation, material behavior
  and photographic lighting of the references. One pair cannot separate model
  limitations from tight budgets, render feature choices or artistic decisions.

## Implemented as production tools

- A contained chart painter generates editable-input albedo/ORM/tangent normal
  assets from positioned contact zones, usable for coatings, touch marks, mineral
  film or other explicit surface histories. Blender integration builds a native,
  packed material, not a report or severity score.
- A metric formed-surround interface reuses the shared annular mesh kernel.
  The independently specified bore and outside profile produce editable native
  geometry and face roles. It refuses nested sections that could cross and never
  caps the bore by default.
- Both are optional, addressable from the normal authoring flow and leave
  existing composers and default routes untouched. The unfamiliar scene example
  remains native-first, and no attempt was made to substitute an Airlock template.

## Validation and the next independent test

The bundled non-Airlock proof is a small service cover and a larger architectural
sample. Two different finish causes and two different formed profiles exercise
transfer without using either submission's assets. Two actual matched Cycles
capture pairs show the finish effect in the same controlled instrument and
masonry views, including a changed view and lighting. The packed scene can be
reopened; native mesh and pure Python checks verify closed material walls,
open bores, winding and atlas-free geometry roles. Each collar was 960 quads with no nonmanifold edges and positive native signed volume. An isolated Blender reopen exported both assets and all six embedded color/data maps; the two packed roughness and metalness channels matched their authored PNG bytes exactly. The pair of 512-pixel map sets took about 0.61 s including two CLI startups on the tested workstation, not including art direction, launch or rendering. The finish is visibly illustrative, not photorealistic. The example's planar chart cannot infer UVs,
understand the referenced history, or remove repetition by itself.

For a subsequent blind evaluation, reserve unseen prompts with genuinely different
assemblies and use histories. Compare one solo native and one solo assisted run
within each model stratum under matched renderer, lenses, resources and deadlines.
Use fresh participants and keep tool timing/usage hidden until blinded image
and motion judgments are sealed. Require editable output, physically grounded
construction, moving highlights and close/withheld views. Record whether the
components were discovered and actually used, then score level realism and
time to a preregistered acceptable result separately. Don't interpret this
local proof, self-rating, or the shorter assisted run as a capability-transfer win.
