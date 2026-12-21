---
name: visual-validation
description: Perform controlled baseline/revised rendering comparisons, photographic review, regression testing and evidence-based visual acceptance.
---

# Visual validation

For matched crops use `pdev.py compare --help`. Supply capture records to verify camera and time, and repeat --region for the target and protected background. Review against the best accepted pass. See [visual direction](../../../../docs/visual-direction.md) for the optional production route.

For separate axis states use `pdev.py assess` with hashed records, actual renders and reviewer. See the coordinator for paths. If unavailable, keep unsupported axes unverified.

Define fixed views and actual acceptance thresholds before editing. Record commit, engine, camera, exposure, seed, time, resolution, quality preset, platform and target features. Capture actual baseline and revised output with matching settings unless the setting is the tested variable. Use uncompressed PNG where possible and preserve raw files.

Inspect side by side at fit-to-frame and 100%, plus targeted crops. Grade silhouette/scale, material response, illumination/contact, optical fidelity, composition and motion separately. Use photographic references as semantic guidance; pixel differences against unrelated photos do not measure realism. The coordinator's `compare` creates aligned contact sheet, amplified diff and numeric MAE/RMSE/PSNR; metrics describe change, not improvement. Do not accept a larger difference as better quality. Review moving sequences for flicker, popping and audio/physics behavior.

Use `gate` to check the evidence manifest for baseline/revised files, reviewed criteria, protected checks and measured performance if required. Gate checks documentation, not actual artistic quality; human or model visual review is essential. Mark untested criteria as blocked, not passed. Preserve screenshots, raw measurements and exact commands. Report only observed findings with explicit limitations.
