# Native geometric craftsmanship: shape the section, not the score

## Choose this move only when needed

Use a shared local shape domain if a damaged or fitted piece should agree spatially with its receiver, or if the transition only looks plausible from the main camera. A glazed bowl with a fractured rim is a worked example, not a required artistic pipeline:

1. Separate silhouette, thickness, contact, and surface optics. Build an editable outer wall and inner wall first, then explicitly shape the rim, foot and chamber floor.
2. Define the fracture once in the object's native domain. Retain the same original coordinates for the detached fragment, its exposed cross-section and glaze. Allow physical loss (kerf and chips) rather than forcing a perfect puzzle fit.
3. Shape the actual fracture section. Porous tessellated clay vs original smooth rolled edge should remain legible with constant lighting and material definitions, at full figure and close range. Keep changes smaller than major wall thickness. Do not attempt to hide mismatched cuts with material noise or grade.
4. Pose and check the detached piece against an actual support. Compare silhouettes and surfaces from locked hero, close, and back-angle cameras. A photograph has no obligation to show all parts in every view, but at least one back-angle should expose the reverse of the corrected feature without obstructing it.
5. Before claiming quality, reopen saved native files with scripts disabled, verify winding/thickness, and inspect native renders. Use optical evidence and physical probes separately. A sound shell is not proof of a natural break; a plausible shadow is not proof of a stable body.

The optional pure-Python helper `studio3d.shellcraft.angular_shell` builds connected inner, outer, lip, floor and fracture sections from your own shape functions without constraining the modeling method. It emits ordinary vertices, faces and material indices. Use it when the topology is naturally a band in angular coordinates; for freeform fracture, occluded features, branch junctions, or spatial undercuts, sculpt in native Blender, section the actual object, and use bounded correction only for an isolated diagnosed error. No new dependency, MCP server or global configuration.

## Why native beat assistance on the prior case

- The strongest native arch's actual authoring script uses shared cube-surface vertices, genuinely chipped corners, radial wedge construction, differential front/back offsets and visible thickness. Its close frame has appreciably more convincing edge layering and rock/footing contact than the Legacy result. Yet the close-up still shows a long dark split behind the voussoirs, uniform slab courses and atypical banks. Its geometry probe passed. A nominal arch radius and footing hit count could not see this artistically significant local discontinuity.
- The fixed-study native fruit used a Hermite radial shape and angle/height-varying asymmetry, with an explicitly placed, bent stem rather than letting a generator decide stem/shoulder topology. The separately archived ApplePhotoreal example used four actual views, a deliberate cavity/calyx and macro photography. Its audit found winding and drop-placement faults despite originally passing the author's counts. Multiple viewpoints and actual thickness/closure transfer; neither apple source is reused here.
- Historical ROZAY Phase III/IV cinematic evidence shows a useful distinction: actual cut-through shapes in the lettering remain apparent in oblique views, while later lighting, wet highlights and smoke are separate enhancements. The adjacent historical Beyond the Signal V19 record is similarly precise about limiting claims: its synchronized drafts use fixed capture settings and identify stretched/crossing upper fragments. Those projects are not comparative evidence for the bowl or the helper. Exact generation of individual historical files is not authenticated by the local metadata.
- The prior geometry correction suite already covers known multiview correspondences and signed joins. On this new case, adding another fit/camera solver would solve the wrong problem: the model does not need to align to a survey or fix just one vertex, but to author a coherent break in a continuous object. The nearest alternatives are native scribeline/Boolean with proper fracture caps or coordinated meshes with custom lofts. Keep direct `bpy` accessible.

## Targeted proof: fresh glazed fracture

The control is a reasonably blocked-out, smooth radially symmetric native bowl with a rounded missing patch and a matching shard. The derivative uses height-dependent asymmetry, deeper local profile/foot transition, a shared jagged but bounded fracture domain, nonuniform rounded wheel rim and physically shaped exposed clay. The staged shard in each arm seeks a convex-hull support plane near a fixed art-directed pose. This uses the new shape changes, so the resulting pose is not pixel-identical. Both are authored from scratch, not from historical content. Same three camera matrices/optics, lamp settings, stage, spectral-free Cycles shading and settings; change list is not a one-variable ablation. No photograph was modeled or sampled.

Find the compared shots in the separate lane evidence `geometry/final/THREE-VIEWS.jpg`. The decisive visual changes are the side-lit irregular seam, warm exposed thickness, and paired fragment in Matched; the stepped macro edge and independently rounded glazed lip in Close; and the full wall's natural noncircular outline high and low in Opposite. The shard is occluded in Opposite even though the break remains readable. Judge the surfaces at native resolution, not only on the board. Comparing this stronger crafted geometry to a deliberately simpler predecessor does not establish a general superiority over equally skilled unrestricted native work. That requires the separate blind, frozen challenge.

### Tool selection

- **Executed:** direct native Blender 5.2.2 from factory defaults; native CPU draft, batch OptiX finals; BMesh convex hull, manifold/winding/volume, and Blender BVH section and camera ray tests on reopens. OpenCV 5.1 reads actual paired render PNGs, assembles comparison boards, and localizes changed pixels vs a coarse unedited slate control; that is not a realism metric. Shell source is constructed through the helper in both arms.
- **Scoped Blender MCP:** prior measured findings showed actual restricted edits, and the guarded ingestion/verification path is appropriate when a live partial repair is genuinely useful. It would add a round trip here without replacing the shared fracture topology or stronger native render; no MCP server started, no duplicated audit.
- **Craft-Anything:** no standalone CLI on PATH and no shell-craft-specific operation established in the prior evidence. No external executable installed. Direct native mesh/material authoring is the executed replacement.
- **Depth Anything / optical fit:** no calibrated photo target for this fabricated subject; monocular projected estimates cannot establish the hidden wall thickness or detached piece fit. Geometry is native and measured with section rays instead. No weights or service invoked.

## Reproduce

From the checkout, use a fresh OUT folder. Windows executable as provisioned; choose CPU `preview` for cheap checks, `final` for CPU 64 spp, or `optix` only on the coordinated NVIDIA computer. Defaults use scripts disabled and no external data.

```text
blender --factory-startup -b --disable-autoexec -t 5 --python-exit-code 2 --python examples/geometry-craft/build.py -- OUT before optix v5 Matched Close Opposite
blender --factory-startup -b --disable-autoexec -t 5 --python-exit-code 2 --python examples/geometry-craft/build.py -- OUT after optix v5 Matched Close Opposite
blender --factory-startup -b --disable-autoexec -t 5 --python-exit-code 2 --python examples/geometry-craft/reopen.py -- OUT
python -B examples/geometry-craft/compare.py OUT
python -B -m unittest discover -s tests -p test_shellcraft.py -v
```

The named wall-ray spans are radial intersections at specified heights and angles; they are not true normal wall thickness or exhaustive self-intersection tests. The hull solver treats the generalized closed shape as uniformly dense, finds a nearby stable face in that idealization, and intentionally sets a near-zero floor clearance without force simulation. The body only directly samples clearance/very-near contacts. The clean studio slate, repetitive throwing grooves, and partly regular fracture cross-section still read too clean in some views. The glaze exhibits view-dependent exposure, and some ring-like feature inside the basin can look authored rather than naturally thrown. The broken shard is complementary by construction with deliberate loss, not validated against a scanned fracture. No solver, render, optical report or passing guard authenticates a photograph.

### Handoff to the more capable visual model

- Decide autonomously which visible defect warrants a geometric revision rather than interpretation of a highlight. Identify a break cross-section and a witnessing angle before recommending operators.
- Learn where edge damage is load- and material-driven, where weathering follows the manufacturing flow, and whether a second physical break would improve the result or turn it into decoration. State what cannot be seen.
- In a blind study compare isolated geometry snapshots (native vs assisted with equal budget) and only then evaluate whole-scene interactions. Do not count the mesh helper, used in both arms here, as the source of all improvement.
