# Author an interior from a brief

Use the Studio3D checkout with Blender 5.2, FFmpeg and ffprobe. Use a fresh output path. This controlled text format handles small worktop scenes. It does not interpret free prose. An author chooses the cast, relationships and mood.

~~~powershell
rtk proxy .\studio3d.cmd search "interior from brief"
rtk proxy .\studio3d.cmd scene --brief examples/lamplight.txt --out study --dry-run
rtk proxy .\studio3d.cmd scene --brief examples/lamplight.txt --out study
~~~

Minimal UTF-8 example

~~~text
study dusk low focus tea seed 17
tea cup center
reading lamp back-left tea
~~~

First line uses setting (study, kitchen, studio), mood (dusk, morning, overcast), viewpoint (low, high, overhead), focus NAME and seed INTEGER (0–999999). Use 1–16 object lines. Start with NAME TYPE center. Then NAME TYPE RELATION EARLIER_NAME. Names are short ASCII identifiers starting with a letter. Case is ignored. Directional neighbors rest on the worktop, even when their reference is elevated.

- Types include cup, book, card, pencil, plant, tray, lamp, bottle, jar and orange. The card represents a sealed envelope.
- Use left, right, front, behind, back-left, back-right, front-left or front-right. Use in a tray or on a book for centered support. If a footprint overhangs, reduce scale, adjust angle or choose a larger support.
- Optional trailing fields in order are surface, scale (0.6–1.5), gap in cm (0–25, zero on supports and center), then degrees (−180 to 180). Defaults use type-specific material, unit scale, 2.5 cm lateral gap and zero rotation. Example line `flask bottle behind tea jade 1.1 4 -15`.
- Surfaces include brass, walnut, jade, clay, ivory, wine, navy, ochre, citrus, paper and sage. Parts such as trim retain their own material.
- --quick renders a 512 px comparison and six motion frames. Default uses 768 px and ten. --no-correct skips the fill trials. The initial pair always uses original lighting.

Open selected.blend and expand the named parents to edit parts. Read plan.json for assumptions and dimensions, composition.json for three camera candidates, selection.json for lighting decisions, built.json and reopened.json for sampled contacts and protected geometry. report.json gives normalized defect coordinates from top left, attempted changes, remaining tone discrepancy, costs and motion peak. Inspect comparison.png, move.mp4 and motion/events.png. The elevated witness never chooses a proposal. A regression can veto the proposed light. Fallback keeps the original in selected.blend and the proposed previews as evidence. A hold needs a revised brief or host fix. Keep initial.blend to revert manually.

The camera uses projected allocation boxes and a sparse visibility grid. Only named focal visibility is required. Lighting uses mood-specific display targets, with rejection for glare, lost contrast, flattened response and framing damage. These heuristics cannot infer intended reflectance or validate physical illumination. No registered Finish plates are assumed. Placement uses conservative footprints and sampled evaluated contact, without rigid-body simulation or a proof against every intersection. Fixed procedural part families, invented room dimensions and short sampled motion limit applicability.

## Craft settings

Material and part refinements are on by default. Geometry uses metres before the item's uniform scale. Use --grain-mm 4.2 (1�12) for nominal growth spacing, --variation 1 (0�1) for the amount of irregularity, and --condition new or --condition handled. Handled lowers roughness on touch parts such as lids, handles and spines. It does not add universal scratches. A stable name and seed preserve the leaf and peel patterns. Some sources of variation, including the render seed and plank offsets, remain at zero variation.

Under a bright surround with few dark focal samples, scene compares a gridded area strip with the initial rig. It limits the lift for dark surfaces, checks loss of lateral detail and records spill on visible neighbors and surrounding pixels. Other scenes use a broad fill bracket. The adjusted target is a display heuristic. Check selection.json, report.json and the actual pictures. Under fallback the proposed comparison and movie are retained as rejected evidence, selected.blend is the original. The restoration hashes show which file was selected.

For registered comparisons of trusted projects see review/Craftsmanship/START-HERE.md. The proof tool requires prior and new folders with the same brief, camera matrices, seed and lights. It isolates craft changes by restoring the prior bounce power in memory and verifies the matching rig before rendering.
