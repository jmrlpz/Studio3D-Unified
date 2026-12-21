# Visual direction and corrections

For a still, name the intended effect, what must survive, the physical cause you suspect and a cheap test. Start directly from an established reference. If direction is open, compare up to three distinct treatments. Use native authoring freely. Scale the review to the consequence of a mistake.

Keep the reference, previous experiment and best accepted scene distinct. Save each pass with its parent, editable scene and dependencies, actual units, camera, time, seed, render settings and change. Record requested device separately from observed execution. Mark unknowns. Reopen a copy to verify recovery.

## Matched inspection

From the checkout, supply the corresponding PNG and capture JSON for each side. Use the existing production_evidence.validate_controls fields. Bind each capture to its PNG with png_sha256. Include transform, units and lens_mm and projection shifts when relevant. Use one scene_id across the comparison and identify each render. The supplied records are trusted author observations. Geometry, simulation state, hidden dependencies and unrecorded settings require separate inspection.

```powershell
.\.venv\Scripts\python.exe -B pdev.py compare --baseline base-eye_m.png --revised key-eye_m.png --captures base-eye_m.json key-eye_m.json --change lighting_id --region base 175 231 300 259 --region sky 15 12 110 45 --region rim 186 78 293 191 --out review-main
```

Use a fresh output folder. Pixel boxes start at the upper left and exclude the right and bottom boundaries. Omit --change for strict controls. Declare exposure_ev only for an exposure test. Without capture records the command checks dimensions alone. Inspect comparison.png, region images and metrics.json. Use a separate matched pair for the alternate view. Treat a view used for tuning as seen.

Judge the actual shape, surface and light. Log the decision and reason. Leave an ambiguous experiment separate. Restore the accepted source and dependencies, reopen and repeat both views with a declared tolerance.

## Other deliveries

For a world, check scale, clearance and supports on a repeatable route before adding finish. For motion, review a low-cost preview, sample six times plus cuts and extrema, and inspect decoded neighbors with `studio3d.cmd continuity --clip preview.mp4 --out events`. Check the loop seam, audio and navigation separately where relevant. Record playback coverage. Estimate delivery from warmed typical and difficult frames at target settings plus encoding, storage and verification. Preserve a preview if the budget falls short. Confirm any change in delivery quality with the director.
