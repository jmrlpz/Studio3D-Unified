---
name: volumetric-rendering
description: Develop fog, clouds, smoke, atmosphere, shafts, fire and participating-media effects with stable temporal behavior.
---

# Volumetric rendering

For luminance and contrast use `pdev.py inspect` with matched clear and hazy views. See the coordinator for paths. If unavailable, check extinction against depth.

Use engine-supported volumetric fog/clouds or measured density fields when available. For homogeneous segments transmission is exp(-sigma_t * distance); distinguish scattering and absorption, and match density to scene scale. Use anisotropy/phase functions with the engine's sign conventions. Model spatial density gradients, occlusion and light transport; avoid emissive fog or flat camera-facing sheets unless deliberately distant.

Construct macro shape first, then multiscale structure; advect fields coherently instead of randomizing every frame. Provide motivated light shafts through occlusion, self-shadowing where feasible, and controlled exposure. Smoke/fire should evolve continuously and interact with scene lighting; use emission and extinction appropriately rather than blanket bloom.

Use adaptive resolution/step count, early transmittance termination and temporal reprojection only if supported. Test history rejection around motion and silhouettes. Inspect against bright and dark backgrounds, moving camera, cut/reset, and close-up. Measure cost separately; provide lower-cost real-time and higher-quality offline variants if needed.
