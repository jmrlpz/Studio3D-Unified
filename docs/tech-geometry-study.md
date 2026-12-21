# Geometry transfer study: keep a designed join, not a render-only match

## Historical evidence, read-only

**Older A/B packet.** `Studio3D-Benchmarks/controller/AB/review` was reviewed in the matched, alternate and native-scale stem views. The matched frame shows different visible shoulder and foot outlines; the top-oblique alternate exposes a broader area of the bowls and makes the stem-to-body occlusion easier to judge. The stem crop shows both shafts occluding into the cavities, with visible cut tips. These are on-screen appearances, not measurements of depth, topology, silhouette error, or penetration. The packet addresses inspection across views and crops, not ranking among methods. Its ratings template is blank. `controller/status.json` describes A/B as a rehearsal; its packet and adjacent archive contain review images and administrative metadata, not traceable original A/B geometry scripts. I did not map its A/B aliases to the later direct-fixed conditions.

| Older A/B input path under `controller/AB/review/` | SHA-256 |
|---|---|
| `lineup-matched.png` | `7e9a864d36dc9856e0b1fbac04575bacbe4c227c4e60fc3e125ee379c2a98bff` |
| `lineup-alternate.png` | `d760e7e58f35d528168e29d52ebe6072fbf6919a0d0439574524a37124228ffa` |
| `lineup-stem.png` | `7f2aee6205d2ad96251c98c79740d3527e0b0a87c8dccb9652807941ffd7b97f` |

**Separate direct-fixed readouts.** Below, measured paths are relative to `Studio3D-Benchmarks/controller/Astra62-Ultra-Direct-Fixed-20261220/technical`. Historical source paths are relative to each condition's `trial/output` folder, obtained from that packet's operator-key-linked seals. Each source checksum matched its existing seal. I read the cited source as text only; no historical source scripts or blends were run.

| Fixed arm | What sealed original geometry text establishes | Independent stored readout |
|---|---|---|
| Unified (`paired-assisted`) | `build.py:26–31,93–102`, SHA-256 `e3d6ba7b7ebc8abfa39a5f881a67c5aca4cfe7da4c0043f869b07426abfdef96`: authored noncircular lobes, explicit profile with depressed crown basin (terminal pole 57.6 mm), bent stem starts at 55.5 mm before the shared seating offset. | `paired-assisted-measured.json`, SHA-256 `73ead8c30932cacc2caff50ec7927a08b7baadbc8a23f58381dffeb41e05650d`: 780 stem/body intersecting triangle pairs, 34,562 body vertices. |
| Native only (`paired-native`) | `build_scene.py:123–189`, SHA-256 `f03f83b50f9fcba0c9db9f398a49c18d2efdb1c5dd04cac8df3154b26cf48918`: Hermite radial profile plus angle/height-varying asymmetry, tip built along a bent centerline; the stem root is explicitly **0.73 mm below** its nominal basin-center origin in the authored path. | `paired-native-measured.json`, SHA-256 `2c9b0d83bae2ac13a60d1fef04da69aabbe46e7b670b8dd8edf0599086955e64`: 552 pairs, 39,362 vertices. |
| Legacy (`legacy-C`) | `build.py:70–75,99–110`, SHA-256 `12bffebeb9c47fda171dbce538892ec66b944e59219bc85b24729f160f36984a`: profile descends to 54.5 mm at the cavity center; explicit tapered stem starts at 53.0 mm before shared apple location offset. | `legacy-C-measured.json`, SHA-256 `835b94ff4ec09ff34ace7476b0dcada95be134b77110408beae48d5b09b4cabb`: 640 pairs, 48,962 vertices. |

Those coordinates establish construction intent, **not** a post-subdivision depth reading. The fixed-block readouts report all geometry/contact checks passing. The triangle count is evidence of intersection, not a physically comparable join depth or defect score. Different body tessellations, meshes and intersecting surfaces change the count. These are not A/B observations. An intentionally tucked join, plausible outline or camera-dependent occlusion is not reason to reshape authored geometry. Neither packet establishes a better apple, an independent credibility score, or framework/model causation.

## Transfer: authored signed join probes

**Hypothesis from the preceding evidence:** if an edit moves visible landmarks acceptably, it still need not preserve a designed interface. A guard using an operator-authored signed distance window can catch a newly created gap or excessive embedding without treating every existing overlap as wrong.

Add optional `joins` to [the mesh correction request](tech-geometry.md), with up to 12 rows. Example:

```json
{
  "id": "tenon-center",
  "other": "Seat block",
  "moving_role": "insert",
  "start_m": [0.004, 0.002, 0.14],
  "end_m": [0.004, 0.002, -0.10],
  "engagement_m": [0.002, 0.010]
}
```

Name the distinct static/evaluated mesh at the source frame and orient the world segment **from the insert toward the receiver**, starting and ending outside both. Both solids must produce one front/back interval, with insert entry before receiver entry and insert exit before receiver exit. Set `moving_role` to `receiver` if the named edit object is the receiver instead. The tool uses evaluated peer geometry and ray-tests the original, proposed and reopened native candidate. It calculates `insert_exit − receiver_entry`: positive is insertion, negative a gap, zero flush. Specify the allowable interval in metres, based on intent, and choose separated cross-section probes before fitting. The window is a refusal check only: it does not choose a fitting target, warp camera calibration, or adjust the output to sneak through. Existing requests without it are unchanged.

The probe is best for an intentionally simple solid section; use an engineering section or collision/deformation review for arbitrary cavities, multiple crossings, overhangs, contact mechanics, exterior visibility, reversed normals, or thin/open geometry. Missing, grazing or ambiguous crossings refuse the edit rather than inventing contact. One good line doesn't validate an entire seam. Mark terrain/full intersections or unresolved protected authored geometry as needing manual review, not `passed`.

## Newly verified non-apple proof

A generated **locating peg and seat block**, with new dimensions, topology and two fitting cameras plus a separate witness. Blender 5.2.2, two CPU threads, no historical renders/assets/scripts. The fixture supplies known 3D control correspondences projected independently via Blender `world_to_camera_view`; think calibrated technical marks or an inspection cutaway, not manually observed marks on an opaque beauty render. The authoring tolerance, three axial probes and 2–10 mm acceptance interval are fixed in the fixture. Unguarded and guarded overembed requests are identical except the optional guard; their fit, holdout and training solution are bit-for-bit identical before the guard's decision.

| Trial | Witness max, before → proposed | Axial engagement, baseline → proposal | Result |
|---|---:|---:|---|
| Intended seat, guarded | 9.933 px → <0.001 px | −3 mm gap → +6 mm at all 3 probes | Accepted and reopened, separately measured +6.00001 mm from evaluated bounds. |
| Excessive insertion, older unguarded behavior | 17.569 px → <0.001 px | −3 mm → +13 mm | Accepted without a join dimension to contradict it. Separate native bounds confirmed +13.00001 mm. |
| Identical excessive insertion + authored guard | 17.569 px → <0.001 px | −3 mm → +13 mm at all 3 probes | Rejected, CLI exit 2, no candidate. |
| Intended labels, probe misses the solids | 9.933 px → <0.001 px | Undefined | Rejected as ambiguous, no candidate. |

The original panel fixture, noisy multiview fit, detached shell/protected vertices, contradictory holdout, and preservation of unrelated animated content still passed. The new check does not certify photographic quality.

```text
blender -b --factory-startup --disable-autoexec -t 2 --python-exit-code 1 --python examples/tech_geometry/study_fixture.py -- fixture .work/new-peg
python -B -m studio3d.tech_geometry .work/new-peg/safe.json --out .work/new-peg-safe
python -B -m studio3d.tech_geometry .work/new-peg/overembedded.json --out .work/new-peg-refusal
python -B -m unittest discover -s tests -p "test_tech_geometry*.py" -v
```

### Questions to hand to Astra 6.3

1. Based on raw matched/alternate/crop evidence, which specific world-space junction or silhouette feature warrants a measurement, and which apparent defect is merely an occlusion/foreshortening artifact? Name any unusable anchor or view instead of forcing a correspondence.
2. Which overlap is artistically intentional (seat, stem, bevel, planted structure) and what minimum/maximum depth or actual witness plane makes that distinction defensible? Mark unknown intent rather than retrofitting a range to a favored output.
3. After reviewing the full native asset, is a bounded deformation sufficient, or should the operator protect the subassembly and redesign the host/piece together? Ask for a section or stronger independent view when a projected success leaves the geometry ambiguous.
