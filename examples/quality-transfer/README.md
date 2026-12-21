# Cedar lap coupon: provision variation by construction

Post-freeze transfer exercise, not a benchmark revision. This coupon is a fresh eight-course lapped wood mock-up. No images, assets or code from another project. Start in a new local output folder.

```text
blender --factory-startup -b --disable-autoexec -t 5 --python-exit-code 2 --python examples/quality-transfer/cedar.py -- OUT
blender --factory-startup -b --disable-autoexec -t 5 --python-exit-code 2 --python examples/quality-transfer/reopen.py -- OUT
```

The control uses two alternating lines of evenly sized, machine-square shingles, with constant pitch and constant weather mask. It has real thickness and the same raised grain as the crafted coupon; it is not a textured plane. The revision keeps the wood species, lighting, camera, render and shader definitions and changes the assembled stock and fields those definitions read. It is a targeted intervention, not independent native benchmarking or an isolated test of one parameter.

| Scale | Physical reason | Carrier |
|---|---|---|
| Course | Separate courses cover the previous fastener area, and installer staggers vertical joints. | Constrained, variable board widths; small course-height drifts; neighboring column joints are generally avoided rather than periodically repeated. |
| Piece | Split boards have uneven butts, cup, uneven taper and local differences in seat. Water enters split ends and deposits down partial pathways. | Native closed thickness with individual ends, tapered cap sections, mild lean, sampled underlying face at each new seat, and wetting weighted near actual end splits/stagger instead of global random grayscale. |
| Fiber | Weather and exposure read along the split and through the butt rather than as metallic edge grime or isotropic speckles. | Local bowed longitudinal grain, narrow split checks modulated by exposed fibers, and separate end-grain shading on signaled cap faces. Real thickness still decides the silhouette and near-edge shadows. |

The paired Matched frame asks whether the elevations and stagger feel less manufactured. The raking witness asks whether the ends have actual depth, local cupping and shadows instead of mottling onto a flat sheet. Use both together. Keep width variation restrained; don't replace a regular grid with irregular repetition. Use the geometry attributes for actual separation, absorptive weathering and protected zones instead of scattering unmotivated damage everywhere.

**Scope of proof.** Reopen verifies closed consistently wound pieces, no collapsed longitudinal pieces, lower-bounded nominal lap, junction-offset differences and exactly matching cameras/lights/render settings. Seat distances are finite samples against the previous course's idealized front; they do not demonstrate absence of all intersections, load/fastener behavior, precipitation history, sub-millimetre anatomy or exterior weatherproof design. The remaining dominant visual limits are synthetic groove repetition and a compressed aging palette. Neither piece is a matched photograph. The transferable outcome is a computationally cheap native starter in which pitch, width, stock edge and weather are authored together.
