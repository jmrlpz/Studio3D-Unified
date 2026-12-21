# Visual acceptance contract
Use these as defaults, not universal artistic thresholds. Set project-specific pass conditions before editing.

| Dimension | Evidence | Failure examples |
|---|---|---|
| Scale/silhouette | wide and close reference comparison | implausible size, primitive outlines, floating props |
| Material | neutral and target illumination | baked highlights, plastic-like metal, flat glass |
| Lighting | locked exposure, indirect and shadowed regions | disconnected contact, light leaks, crushed blacks |
| Optics | grazing and transmitted views | absent thickness, incorrect reflections, fake haze |
| Motion | matched short clips and events | shimmer, ghosting, pops, temporal inconsistencies |
| Function | explicit protected regression checks | broken controls, media, seek or export |
| Performance | real target capture with hardware/settings | frame-time or memory regression beyond budget |

Review with a 0–4 rubric: 0 missing; 1 conspicuously artificial; 2 functional but flawed; 3 credible with minor deficiencies; 4 reference-quality for the chosen shot. Establish minimum scores by dimension and record reviewer and justification. A metric or automated gate cannot substitute for visual inspection. Never claim photographic truth solely from a high score.

For a targeted improvement require a clearly observed reduction of the named defect and no protected regression. Use matched views, disclose intentionally changed settings. When no renderer or target hardware is available, keep the affected criterion blocked. The `gate` command verifies manifest completeness and file existence; it does not interpret images or validate claims.
## Separate decisions

The v2 assess command checks review records with content hashes. Separate execution correctness, technical integrity, reference fidelity, physical plausibility, visual authenticity and performance. Revisit each axis after changing the scene. Use unverified for missing independent evidence. See templates/REVIEW.json. Keep review inputs and the original independent verdict with the project. No score from a model that created the scene should decide a comparison on its own.
