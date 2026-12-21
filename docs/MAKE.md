# From a short turn to an editable display

Use local, trusted files and fresh directories. Record a single solid on a contrasting matte background, centered on a fixed vertical axis. Use a level orthographic view, constant positive viewing azimuth increments, one full revolution without duplicate endpoint, 8–48 even frames, 120–960 pixels per side and MP4 or MOV under 48 MiB. FFmpeg and ffprobe must be on PATH. Building needs Blender 5.2. No vision model is required.

~~~powershell
rtk proxy .\studio3d.cmd search "turntable product"
rtk proxy .\studio3d.cmd make --input spin.mp4 --height-m .12 --out study
rtk proxy .\studio3d.cmd make --input spin.mp4 --height-m .12 --capture study/capture --plates registered --out refined
~~~

Default plinth builds a display. Use --style dial on both calls for an instrument with a linked smaller control. Use only squat solids with a flat top for dial. Applied style, trim, cap, lights and camera are design choices. The inferred outer hull cannot reconstruct hidden openings or concavities. Confirm scale and crop. Inspect selected.blend, preview.mp4, report.json and motion/events.png. Peak cells are zero-based from top left and can reflect ordinary motion. Examine neighboring frames before changing light keys. Review means ready for inspection.

For measurements alone use studio3d.cmd outline --video spin.mp4 --height-m .12 --measure --out capture. Inspect frames.json, raw-NN.png and checked-NN.png (one-based). A weak fragmented outer row may be discarded at each end, with less than 1% total foreground loss. Weak isolated edge pixels can also be discarded. The interior must be contiguous and stable across thresholds. These tests cannot detect every subpixel gap. A hold keeps diagnostics and skips geometry. Reacquire at higher contrast or losslessly, keep a clear margin and model true openings separately. Registered --views remains strict. Pass --capture only for trusted completed measurements, with identical video, height and operator. Retain the original evidence directory.

Optional registered/ needs 1.png, 3.png, 5.png, 8.png plus mask-N.png for each, white over the main control with a narrow margin, matching the generated scene and camera exactly. Training uses 1 and 5. Verification uses 3 and 8. Supply genuine matched references or omit this step. An unrelated photograph will give misleading results. Use source.blend to undo. Fallback retains the original and returns exit 1. See fit/training.json, fit/held.json and fit/comparison-*.png. Keep trial files separate from selected.blend.

For an existing registered scene use [Finish](FINISH.md) with optional JSON field `"solver":"local"`. It estimates base RGB, metallic and roughness from measured responses, limits each update to 0.28, freezes metallic on step two and uses at most eleven proposals. Inspect rank and training steps. A poor starting point, lighting mismatch or low rank may favor the original default sweep. Explicit controls remain separate. Protected checks include mesh hashes, other slots and their direct Principled values at the starting frame. They do not prove every driver, node or curve invariant. Only selected.blend from verified results is approved by software. Human visual review remains pending.
