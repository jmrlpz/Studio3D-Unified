# A working guide for the receiving model

Use the smallest tool that can answer the current question. Work in metres. A model chooses what to change. The tools can measure geometry, do arithmetic, render a candidate and reject regressions. Keep the final aesthetic decision with a reviewer.

## If someone sends you task.json

1. Read goal, acceptance, constraints and the signed error. A positive joint error means the landing sits too high. For a relative move, negate the signed world error. Blender Z is up. After import, glTF Y is up.
2. Read the procedure with the matching symptom. If you can see images, inspect the joint crop and protected profile. Otherwise use both signed joint measurements. Avoid claiming aesthetic acceptance.
3. Copy only the response object, preserving field names, units and verify order. Replace the third delta and prediction. Return JSON alone. The operator binds your answer to the task ID and base revision. Do not repeat a consumed answer.
4. Read the new measurements before another action. If the test passes and another check fails, keep the old version. If the cause is uncertain, first distinguish a bad source surface from a conversion problem by comparing the two engines.
5. Two rejected formats switch to choices. Return only the chosen integer under the key choice. That path is recorded as a preset. Never claim it as unaided reasoning.

Example for a hypothetical landing 8 mm below its neighbours, with no parent scale.

```json
{"operation":"set_transform","asset_id":"landing","space":"world","delta_m":[0,0,0.008],"prediction":"Raise both top joints to zero residual","verify":["landing_gap","walk_route","profile_views"]}
```

## If you are designing something else

Start with fixtures/orrery.json or schemas/Scene.v1.json. Choose a coherent subject, a metre scale and an alternate view that exposes hidden thickness. Use lowercase unique IDs. Supply world centres, full dimensions, Euler degrees, linear RGB and material factors. Primitives are box, sphere, cylinder, tapered cone and ring. Pick bevels below half the narrowest dimension. Protect features that must remain framed in both cameras. Declare support pairs only where a world-aligned top and bottom really should touch.

Run compose into an unused folder. Read review.json and inspect both PNGs. A positive signed gap means the upper part floats. For a translation, take the base_sha256 of the generated scene.json from review.json. Supply that exact scene as --spec, plus --edit with the following shape, using the actual hash and object ID. Use a different output folder and retain both candidates. Protected objects cannot be moved by this operator.

```json
{"schema_version":1,"base_sha256":"REPLACE_WITH_HASH","asset_id":"stand","operation":"translate","delta_m":[0,0,-0.01]}
```

For a broader revision, prepare a new scene specification for the operator to review. An axis-aligned bounds test cannot prove exact support on curved geometry. Check contact and depth ordering visually. Keep the last verified source.

## Avoid three recurring mistakes

- **Units and signs.** If a dock is 20 mm low under a 1.6× parent, its local movement is +0.0125 m. Declare the coordinate system before translating.
- **Mirrors.** Determine the desired direction in screen space first. An object to the right of centre looks inward toward screen left. With a mirrored parent, local positive X can point left. Verify the projected nose and pupil separately.
- **Packed maps.** For a glTF ORM map, roughness is green, index 1. Read the byte as linear data and divide by 255. Divide desired roughness by that decoded value to get the multiplier. Never use a reciprocal color correction to compensate for a wrong channel.

## Let tools do the arithmetic

Run `.\studio3d.ps1 calculate` to see input order. Prefer a named request with immutable measurements and a small choices object. This avoids copying long number lists. Give it to calculate --request FILE.json.

```json
{"operation":"scale","measurements":{"r":249,"g":106,"b":229,"target":0.3035},"choices":{"channel_index":1}}
```

The six functions cover perspective displacement and signed gaze, scaled joints, linear RGB gain, ball release, a paused input route, and cyclic sampling with device latency. They require their documented input assumptions. A successful calculation still needs a render or replay.

For an external chat, ask the operator for the relevant packet only. Never ask for API keys, the full project, private media or the answer key. If the target is subjective, state which judgments still need review.
