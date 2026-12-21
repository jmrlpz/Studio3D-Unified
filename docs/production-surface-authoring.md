# Make use-history visible in the surface, and construction visible in the silhouette

Use the native authoring path for the scene. Reach for these bounded components
when the part needs them; neither command generates your whole project.

## 1. Physical wear with a location and a reason

Example: identify where fingers sweep, a fitted tool strikes, a gasket deposits
residue, or moisture reaches a surface from a joint. Specify those zones in metres
on a single planar UV chart. Use different cause placements for otherwise identical
panels. Don't put a uniform scuff halo around every rectangle.

```powershell
.\studio3d.ps1 surface --spec examples/surface-chart/cover.json --out projects/cover-look --dry-run --json
.\studio3d.ps1 surface --spec examples/surface-chart/cover.json --out projects/cover-look --json
```

Create the output parent if needed. On POSIX, use `./studio3d.sh`. The same
command completes a clean set of base-color, packed ORM and tangent normal PNGs
and preserves the source specification. Set `size_m` to the chart's physical
size; the chart runs from the bottom-left `[0,0]` to the upper-right
`size_m`. The ellipse is modeled in chart metres, so doubling geometry size
without updating the chart changes the physical look. Change the seed for local
irregularity, the ellipse for placement, and each layer's material for intent.
In overlap, later zones blend over earlier zones; relief accumulates in metres.
Use an explicit `base_color_srgb` triplet, not a display tone-mapped screenshot
sample. The application decodes it once to linear for mixing and saves as sRGB.

In Blender Python (with this checkout added to `sys.path`):

```python
from studio3d.surface_blender import new_material
candidate = new_material("Cover / localized use history", revision_maps)
# Inspect and assign this new material only to the intended, correctly UV-mapped face.
obj.data.materials.append(candidate)
```

The adapter makes a new editable material and packs its three images. It
does not assign faces, alter geometry, or modify an existing material/image ID.
For Three.js native UVs use `SRGBColorSpace` for base color, `NoColorSpace`
for data maps, the same ORM texture for roughness (G) and metalness (B),
and the tangent normal directly; use factors of 1. For textures manually
attached to imported glTF UVs follow GLTFLoader's flip convention (`flipY=false`),
rather than flipping the normal again. The chart red channel is neutral AO,
not a baked light/shadow; avoid multiplying it as a quality signal.

## 2. Build a true recessed opening, not stacked flat rings

Use the user's desired section dimensions. Outside and inside contours each
have their own radii and exponent, so a squared outside can transition into
a circular reveal. Use lower/upper lips and a recessed throat; do not bury
the shape against an uncut wall if through-visibility is required.

```python
from studio3d.formed_surround import new_blender_surround
# Each row: z, outer half-width, outer half-height, outer exponent,
# inner half-width, inner half-height, inner exponent; metric XYZ.
collar = new_blender_surround("Service penetration", [
    [0,    .066, .053, 6,   .045, .035, 4],
    [.01,  .064, .051, 5,   .042, .032, 3.7],
    [.024, .052, .047, 3.5, .032, .030, 2.5],
    [.039, .045, .043, 2.5, .029, .028, 2],
])
collection.objects.link(collar)
```

The object is initially unlinked and fully editable. face-domain `surface_role`
identifies outer wall, bore, top and bottom rims. Skin thickness varies with
section; this is not a fabrication check or an automatic boolean in existing
walls. The bore remains uncapped; mount it around a real cutout for pass-through.
No UVs are inferred on the curved part; use native unwrap or material mapping
separately. The measured charts above are for planar geometry.

## Local executable proof

Build both charts in the same fresh output parent, using the example JSON
files and output subdirectories named `cover` and `masonry`. Then use the
native demo script (trusted bundled code; no embedded scripts):

```text
blender -b --factory-startup --disable-autoexec -t 3 --python-exit-code 3 -P examples/surface-chart/blender_proof.py -- path/to/output-parent
```

It writes an editable packed scene, two matched control/candidate pairs and
native mesh topology receipts for a small instrument boss and a larger facade
sleeve. The two captures within each pair hold geometry, lights, focal length,
camera, and seed fixed. Only the cover and masonry materials change. Alternate
view also uses a different lighting direction to expose brittle results.
This demonstrates usable authoring and real render changes, not photographic
acceptance or proof of a benefit for an independent model.

For detached reopen and portable inspection, run the checked-in `reopen.py` with
the saved .blend and an output destination, with auto-execute disabled. It
checks that the two native node graphs retain packed images and that their
GLB includes base color, combined metallic/roughness and tangent normals.
The proof GLB emitted all six images internally. Blender warned that one
sampler was being selected when packing the data channels; both use the same
input UV sampler. A separate decoded comparison confirmed exact green and blue
bytes in both resulting ORM maps. No browser playback timing was measured.
