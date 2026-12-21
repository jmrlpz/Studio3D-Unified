# Make a dimensioned masonry opening

Use this optional operator when the opening is a level, symmetric single pointed (or semicircular) arch and the spring, span and crown are established. It does not infer architectural style or unknown foundations from a photo. Continue with native Blender for skewed, ogee, segmental, multi-centred or unregistered openings.

```powershell
py -3.13 -m studio3d.masonry_build --help
py -3.13 -m studio3d.masonry_build --out new-master --span 2.4 --spring 2.1 --rise 1.75 --views front three-quarter rear side rake held
py -3.13 -m studio3d.masonry_build --out new-runtime --lod runtime --span 2.4 --spring 2.1 --rise 1.75
py -3.13 -m studio3d.masonry_build --out observed --landmarks measurements.json --base-z 0 --lod runtime
```

Run at the framework root using an installed Blender from PATH, usual Windows installation or STUDIO3D_BLENDER. No GUI plugin, network or external model is required. The CLI uses script-disabled, factory-clean background Blender and never overwrites an existing output folder. Width, height and scale are metres. Frozen seed affects joints and worn arrises, not the opening. Pure geometry is also available as `studio3d.pointed_masonry.masonry(Opening(...))`. For an existing authorized native scene, load `adapters/pointed_masonry.py` from a trusted project and call `author(..., material=your_material, collection_name='...')`; it adds a new ordinary collection without resetting other data.

### Observation contract

For metric evidence, supply a registered Z-up `studio3d.metric_landmarks.v1` packet with `spring_left`, `spring_right`, and `crown`: observed stereo support, independently registered camera-to-world rigid transform, matching finite camera and world coordinates. Supply floor Z separately. Without a grounded datum the build is held. Inferred depths, missing points, inconsistent transformation, off-plane/asymmetric structures or incompatible span/rise stop the fit. Measurements must refer to the same intrados or designated mould edge; the operator cannot identify the correct semantic edge itself. Nominal dimensions are author instructions, not recovered measurements.

The section is a pair of circles through both springs and the common apex. Only three input roles constrain it; opposite face, wall thickness, course bond, moldings, foundations and surface wear are design hypotheses. The local origin is centred on the threshold; the receipt gives translation/yaw to place the local asset back in the measured world. +X spans the opening, +Y goes through the opening, +Z is up; glTF uses standard Y-up conversion.

### What is real geometry?

Each voussoir has a load-direction radial bed, small physical joints, an intrados, front/rear return and a continuous cross section. Three moulded rings use independent stones, crown-crossing keystones, spring imposts and base transitions. The outer wall has straight head joints and a scribed contact against the extrados. Ashlar, top coping and returns are closed solids. The construction is not a structural engineering analysis; do not infer load safety.

The native master keeps individual named, metre-UV'd stones. The runtime uses fewer longitudinal/profile samples with a reused bond and four aggregate role meshes; individual islands are not boolean welded together. Reopen the two .blend files with `examples/pointed_masonry/verify_native.py` to compare aperture rays, UV presence, manifold edges, footings, positive volume and triangle budgets. Where a mortar seam exposes sky or a visual gate fails, preserve it and inspect; the sampled metrics do not certify surface-wide fidelity.

### Material / scene integration

The editable collection name is `Sanctuary.Masonry`; runtime mesh roles are arch, jamb, coping and ashlar. Slot 0 receives the chosen stone. The optional `examples/pointed_masonry/bind_stone.py` accepts a new destination, a compatible calibrated diffuse-plate fit and the integrated checkout containing `adapters/plate_runtime.py`. It binds packed colour on the native master or a triangulated UV/tangent, diffuse and normal derivative for glTF. Do not equate box-projected colour with tangent-normal shading or claim a single repeating scan is a unique texture atlas.

### Evidence and limits

See evaluation `geometry/PROTOCOL.md`, `geometry/REPORT.md`, `geometry/masonry-comparison.jpg`, `vision-reopened.json`, `old-vs-new.json` and the separate `plate-native` / `plate-runtime` artifacts. `examples/pointed_masonry/photo_study.py` reproduces a non-metric profile cue from the Met Open Access photograph of [Doorway from Moutiers-Saint-Jean](https://www.metmuseum.org/art/collection/search/470313). This is not a 3D recreation of that monument; figural sculpture, tympanum, aging, chipped masonry and lighting remain materially different. The sanctuary is original. The operator is demonstrated for architectural cuts, not general organic/anatomical sculpture, arbitrary photos or independent model performance.
