---
name: material-engineering
description: Build or correct physically based materials, roughness, metallics, skin, glass, wet surfaces and texture response.
---

# Material engineering

For editable shader variants use `pdev.py native swatch` with Blender + material spec. See the coordinator for paths. If unavailable, compare grazing highlights under two lights.

Start from reference under neutral lighting and target lighting. Calibrate scale, not just appearance. Use base color without baked highlights or shadows for standard PBR workflows; use sRGB for color maps and linear/data sampling for roughness, metalness, normals, AO, height. Check normal-map handedness and tangent basis.

For dielectric surfaces, estimate normal-incidence F0 = ((n1-n2)/(n1+n2))^2 (air-to-glass around 0.04 for IOR 1.5). Use the engine's actual BRDF convention; do not double-apply gamma, Fresnel, or roughness squaring. Metallic base color represents conductor reflectance; avoid arbitrary partial metalness except mixed/filtered regions. Use GGX or engine-standard microfacet response, energy conservation, and measured material ranges where available.

Use micro-normal/roughness variation at physical scale. Displacement is for silhouette/contact changes; bump/normal maps for smaller details. Weathering follows water, contact, gravity, abrasion and exposure, not uniform noise. Wet layers alter roughness and optical response, not merely saturation. Glass needs thickness and correct transmission/reflection; thin-sheet approximations only when the shot supports them. For skin use calibrated subsurface radius, varied roughness and anatomically plausible textures.

Render swatches under neutral HDRI, broad and grazing lights, then in scene with identical exposure. Compare highlight width, grazing behavior, silhouette, texture scale and contact. Avoid excessive bloom, specular clipping and uniform gloss. Inspect shader permutations and runtime cost; document compromises.

## Author location-specific wear

For a planar UV face, `studio3d surface --spec chart.json --out NEW` generates authored PBR maps with wear only where the declared grips, strikes or deposits occur. Use a matte control and one oblique held view. See the project production-surface-authoring guide.
