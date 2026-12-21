# Coastal geology, rooted cover and structural bearing

Use this when a cliff reads like an extruded heightfield, a floating rock shelf, or a line of loose props. An ordinary heightfield is still cheaper for a monotonic bank. This operator is an **authored geological hypothesis**, not a scan, time-evolution solver, scene reconstruction from a photo, or proof of photorealism.

## Run it

From the candidate worktree, using local Blender 5.2.2 or compatible, launch against a **new** output directory:

~~~powershell
$bl = 'C:\Program Files\Blender Foundation\Blender 5.2\blender.exe'
& $bl -b --factory-startup --disable-autoexec -t 1 --python-exit-code 9 --python adapters/coastal_section_trial.py -- --out D:\scratch\coast-master --method weathered --quality master --shots hero,shore,player,held
& $bl -b --factory-startup --disable-autoexec -t 1 --python-exit-code 9 --python adapters/coastal_section_trial.py -- --out D:\scratch\coast-runtime --method weathered --quality runtime --corridor --pier-base -0.14 --glb --shots held
~~~

`--corridor` reserves the integration fixture’s walkable region and excludes water because the player owns the tidal system. Omit for a standalone contextual patch. `--fine-master` enables an optional higher-cost master, not needed for collision. `--method native` is a monotonic displaced shoreline; `fracture` adds dip/slip and erosion; `weathered` also uses locally clipped spall planes and erosion on the crest. All are same-author engineering controls, **not independent model benchmarks**. `--match-master-budget` sets the native control to 38,996 land triangles to match the weathered master at equal camera/lighting and shrub count.

The script does not use downloads or services. Inputs: explicit native metres, seed, tide datum, world extents, bearing rectangles with target heights, and optional excavated route. It cannot infer scale, building foundations, tides or rock type from a picture. Re-using a destination is rejected. Zero external Python dependencies in the core field/mesh builder; Blender adapter uses bundled bpy/mathutils. No installations, global preferences or MCP server are required.

## Use in a native build

~~~python
# Add this worktree's adapters directory to sys.path in the authorized Blender process.
from coastal_section_native import build, CoastalSection
from studio3d.coastal_section import Footing, ServiceCorridor
pads = [Footing(-2.8,-1.2,-.28,.58,-.14),Footing(1.2,2.8,-.28,.58,-.14)]
g = CoastalSection(seed=43, footings=pads, inland=7.65, corridor=ServiceCorridor())
part = build(g, mode="weathered", quality="master", include_water=False)
z, normal = part["surface"](0,0)  # native raycast on actual rock; check for None
~~~

Collection `S3D.Environment.Coastal` is append-ready. Meshes are named `ENV.FracturedCoastalFoundation`, `ENV.SaltFescue_and_SeaThrift`, `ENV.WindPruned_SaltScrub`, and optional `ENV.Nearshore_Sea`. The CLI saves `coastal.blend`, selected PNGs, `report.json`, `ground.json` and (with `--glb`) `coastal.glb`. The API itself does not change existing sources or cameras. Use a factory-startup/background process to export the standalone fixture. Basal roots use actual post-meshing supports rather than an independent height-map guess. X east, Y inland/north, Z up; native output and grid are in metres. glTF obeys standard Y-up; **never apply a second unit/up-axis conversion on import**.

## How the bedrock works

The face is a folded metric surface with independently spaced joint traces, local dips/throws and nonuniform persistence. Beds thin out and peel at different locations. Partial wave-notching and lower shelves can create genuine overlapping vertical intersections (roof / void / floor). A single welded mesh joins the inland top and closed substrate; end faces and inland cutoff are artificial **study boundaries**. Do not present them as natural coastline; continue the patch or hide the cut adaptively. This is not a general implicit cave/tunnel generator. Both layouts are seeded; the warm/dry botanical and lithological material parameters are priors, not field measurements.

The optional corridor displaces the seaward footprint of the rock to support the complete approach. It excavates a bed beneath the declared walking slab without creating a traversable plank or bridge. The rock top under route X ±2.66 m, Y −5.25 to +6.1 m stays below −0.09 m; target floor is −0.035 m. Pier bearings within the route must agree with subgrade. Center, edges and corners are independently sampled; incompatible support elevations are rejected before building.

## Validation, LOD, and fallbacks

- Small CPU-only checks: `py -3.13 -B -m unittest discover -s tests -p test_coastal_section.py`.
- Heavy execution: two-direction edge incidence, native raycasting on footings, real basal midrib indices and sampled roof/void/floor, plus independent Blender reopen/reimport with `adapters/coastal_readback.py --src PATH --out NEW --mode readback`. Numerical contact does not judge the view.
- A coarse draft met topology gates but exceeded the 5 mm seat limit (56.3 mm). Widening the **level backing field** around the declared footing before triangulating fixed it. Missing bearings, nonmanifold edges, excessive footprint error or root drift now veto export rather than publishing unsafe terrain; retry with a wider planar field, finer mesh or revised lawful layout.
- Runtime is independently resampled and provided with explicit ground-grid holes, not falsely treated as master geometry. Grid is a conservative **point** witness, not automatic capsule collision. Do not interpolate across missing or submerged cells. Structural/route checks must be repeated after integration; the runtime renderer is independent.
- Native mesh carries dimensionless point fields `s3d_weather`, `s3d_wetness`, `s3d_stratum` and metre-valued `S3D_MetricUV` (top XY, seaward face XZ). Pass a tested Blender material as `bedrock_material=...` when appropriate. Patch textures are not proof of the site's geology. Final glTF uses explicit linear vertex albedo and roughness prior; native shader graph, bark grain and water optics need not match glTF. Do not double-multiply linear vertex color by the rock base swatch.
- Evidence outside the Git tree: `Studio3D-Benchmarks/Perceptual-Production-Evaluation/environment`. Read `PROTOCOL.md`, `REPORT.md`, `geology-comparison-review.png`, matched individual PNGs and `readback-{master,glb}/readback.json`. The separate `sanctuary-*` assets include the integrated approach; they are not interchangeable with the free shoreline comparisons.
