# Recovery from a rejected contour

Use trusted local inputs and new output folders. Run from the checkout. Start with the existing offline setup if the local environment is absent.

~~~powershell
rtk proxy powershell -ExecutionPolicy Bypass -File Setup.ps1 -Offline
rtk proxy .\studio3d.cmd search "low contrast silhouette"
rtk proxy .\studio3d.cmd trace --retry --image front.png --side right.png --height-m .3 --measure --out measurements
rtk proxy .\.venv\Scripts\python.exe -B -m studio3d.turntable --retry --clip spin.mp4 --height-m .3 --out shell
$views = (Get-ChildItem .\frames -Filter *.png | Sort-Object Name).FullName
rtk proxy .\studio3d.cmd outline --views $views --height-m .3 --out solid
~~~

**Choose the acquisition model first.** For an upright open shell, trace needs a centered opaque front and preferably a true 90° side. Pass an independent --check-diameter-m if available. The turntable path requires FFmpeg and ffprobe plus a level constant-speed full revolution with 8–240 evenly timed frames in multiples of eight. Six angles can veto the two-axis model. Without the executables export ordered stills. The --retry switch keeps raw observation first. Only a rejected observation invokes a planar RGB border fit, two threshold tests, median filtering and three-pixel closing. The derived silhouette has to clear the original observer. Compare overlays to originals and read unsupported rows. No OpenCV or network required.

**For a solid**, use outline with 8–48 even, zero-padded, uniformly spaced JPEG or PNG frames. Start with world X to screen right. Increase the projection direction from X toward Y, as for an object rotating clockwise about +Z viewed from −Y. Do not include the repeated endpoint. Lock square pixels, orthographic scale, horizon and rotation axis through image center. Height sets scale. Leave a clean border and avoid shadows touching the subject. Level camera, known rotation and connected convex sections are assumptions. A reversed or mirrored sequence can still fit. The operator cannot detect every wrong acquisition model.

Add --measure for masks and shape.json only. --dry-run on outline checks routing, paths and counts without decoding. Missing Blender selects measurement. Use STUDIO3D_BLENDER for a custom installation. Existing CLI search reports executable paths, not proof of a working installation. Inspect report.json, per-frame masks, source hashes and measured error. Exit 1 indicates a hold. Discard derivatives without verified.json after a native failure.

The fitter intersects projected half-planes at each height using 128 radial directions. A straight edge replaces interior samples only when every interior residual is at most one pixel. Cap rows stay measured. The last view cannot tune the fit but its opposite is present. The 2.5 px veto checks consistency, not independent accuracy. A periodic radial mode above 2% is a candidate only. Facets generate peaks too. Obtain denser raking-light detail, cross-sections or depth before inferring grooves, holes or decorative depth. Attached shadows can survive the gates.

**Inspect appearance separately.** First-view median RGB seeds an editable Principled material. Per-frame highlight tails, channel saturation, dark fractions and brightness drift describe the image. Neither roughness nor reflectance is recovered. Two fixed Cycles renders test one exposure change within ±2 EV. Only a median display error improvement above 0.003 without increased clipped fraction and with an unsaturated target can survive. A clipped target triggers a diagnostic bracket and restoration. A finish hold can coexist with geometry review. Inspect decision.json, baseline.png and trial.png. The reopened candidate.blend is the selected derivative. baseline.blend remains the rollback point. This path creates a new scene and never repairs an arbitrary existing scene in place.

For difficult backgrounds use a clean plate or registered masks on an opaque contrasting field. For true material or lighting work acquire fixed exposure, response calibration, a gray target, paired polarized views and a withheld light. Use [fit](FIT.md) only with validated registration. Keep the original footage and frame timestamps.
