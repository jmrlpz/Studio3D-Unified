# Plain-background vessel study

For a controlled video see [turntable reconstruction](TURNTABLE.md).

When an independent maximum diameter is known, add `--check-diameter-m METRES`. A mismatch over 5% holds the build, preserves observations and overlays and returns exit 1. The check never rescales the geometry. Without it the diameter is unverified. Even agreement cannot establish local detail, depth or true contact.

Use a near-level, centered photograph of a single open upright pot, vase or cup without a handle. Leave clear margins and use a quiet background that contrasts with the object. Specify measured height in metres or record it as an assumption. A second photograph from the right (+X toward the origin, screen right along +Y) can estimate elliptical sections. Use a long lens and unchanged orientation. For a calibrated mesh and alpha plates see [fit](FIT.md). For handles, spouts, lids, tilted or obscured subjects use native modeling.

~~~powershell
rtk proxy .\studio3d.cmd trace --image front.jpg --height-m 0.24 --out projects\study --dry-run
rtk proxy .\studio3d.cmd trace --image front.jpg --height-m 0.24 --out projects\study
~~~

Add `--side right.jpg` to both commands for a pair. Use `--measure` to write overlays and JSON without Blender. Dry runs write nothing. Holds return exit 1 and a recovery suggestion. Use a new directory for each attempt. A full run invokes local Blender twice with scripts disabled and four CPU threads. It builds study.blend from numbers and opens it afresh to test the mesh and produce two Cycles previews. Discard the derivative to roll back.

Read inspect_first for the largest uncertain spans, expressed as fractions above the base and rows in the downsampled overlay. Orange marks inferred edges, green shows locally supported rows after smoothing. Compare both against the input. Inspect the lip, shoulder, foot and object silhouette at full resolution. If an edge follows a reflection or the floor shadow, reacquire or edit the rings before material work. Models without vision should pass the overlay and both views to a reviewer and keep visual approval pending.

The detector estimates backdrop color by scanline, follows paired contrast edges by dynamic programming and smooths section curvature. It interpolates weak rows, approximates visible end ellipses and preserves gradual lateral drift. The height scales pixel proportions under weak perspective. Reliability fractions describe local evidence only. Depth from one view, orthogonality between views, wall thickness, opening, floor, neutral glaze and studio lights are assumptions. The front camera is orthographic and the angled check shows the same inferred geometry. Neither is a calibrated camera solve. Coverage checks can miss clutter or erase real detail. Self-overlap checks exclude faces sharing a vertex. No watertightness claim for fabrication, material recovery or artistic acceptance.
