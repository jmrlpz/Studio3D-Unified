---
name: asset-acquisition
description: Find, evaluate, license, import and optimize scanned or professional 3D assets, PBR textures, HDRIs and environments.
---

# Asset acquisition

For hashes and missing metadata use `pdev.py asset-audit` with manifest + local assets. See the coordinator for paths. If unavailable, mark rights unresolved.

Define the required object, physical dimensions, visible angles, texel density, LOD, material channels, collision and license before searching. Prefer real scans for natural/aged irregular surfaces; use authored meshes for clean manufactured objects or controllable deformation. Avoid downloading entire libraries speculatively.

Check source page and license of each exact asset; record URL, author, license identifier, attribution, redistribution constraints, file hash and relative destination in the manifest. Do not assume all Fab or Sketchfab assets are freely redistributable. Do not use scraped proprietary game assets. Preview representative assets at final camera distance before bulk acquisition.

Import a small sample. Verify meters, axes, pivots, normals/tangents, UVs, non-manifold edges where relevant, material slots and texture color spaces. Preserve original files separately where permitted; derive runtime variants with documented settings. For glTF use correct channel packing (occlusion R, roughness G, metallic B when packed ORM), normal conventions and extension support. For Unreal, inspect import settings and actual materials; do not assume automatic mapping.

LOD/streaming: reduce invisible geometry, preserve silhouettes and contact detail; use engine-supported compression/mipmaps, texture arrays or virtual textures only where supported. Calculate texture cost including mipmaps; validate memory in engine. Maintain a licensed asset manifest; use the coordinator's `asset-audit` to verify local file hashes and metadata. Final acceptance: realistic scale, no obvious repeats, no missing maps, no unexpected licensing obligations, and measured budget compliance.
