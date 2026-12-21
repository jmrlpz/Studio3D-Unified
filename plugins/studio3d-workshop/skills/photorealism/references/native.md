# Blender workflow

Choose the level that fits the work. Keep native code, artistic judgment and any existing scene pipeline. Units for new scenes are metres, color inputs linear RGB, new cameras horizontal sensor fit. Only open trusted local files. Calls start a separate factory Blender with automatic script execution disabled. The plugin's own Python runs explicitly. No sockets. Inputs and native scripts must be trusted. A render engine is a code execution environment.

## Ready to run

From the distribution root use the commands below. A skills-only install can use the full path to scripts/pdev.py and this folder's cup.json. Supply --blender PATH when executable discovery fails. Use a fresh output directory each time. Blender 5.2.2 was tested. A project can keep its own custom shaders and rendering backend.

```
python pdev.py native build --spec plugins/studio3d-workshop/skills/photorealism/references/cup.json --out model
python pdev.py native audit --scene model/scene.blend --spec check.json --out geometry
python pdev.py native cycle --scene model/scene.blend --spec check.json --out revision
python pdev.py native capture --scene revision/selected.blend --spec frames.json --out views
python pdev.py native swatch --spec surface.json --out comparisons
```

For check.json use `{"subject":"Cup","support":"Shelf","target_luma":0.24,"width":480,"height":360,"samples":8,"max_trials":4}`. Use an exact mesh name. Instead of support you can set support_z in metres. Frame comparisons require a deliberate exposure aim. Replace target_luma with reference, a PNG path relative to the spec, to match a reference mean. No target means preserve the initial mean. Equal mean does not guarantee equivalent lighting. Inspect the proposed move first. Do not use a top bound as terrain contact.

For frames.json use `{"frames":[1,4,9],"samples":12,"width":640,"height":360}`. For surface.json try `{"kind":"metal","roughness":[0.13,0.34,0.62],"samples":12}`. Optional device is CPU by default or OPTIX on a configured NVIDIA installation. Use a supported Cycles device name. Preview jobs set Cycles, denoising, seed 18, RGB 8-bit PNG, disable compositor, sequencer and border, and limit dimensions to 2048 and samples to 256. Audit does not change render settings. Capture accepts up to 96 frames. Bake simulations first. These are review copies. Transfer approved edits to the original project deliberately.

## Programmatic access

In a native Blender script insert the absolute path to this skill's scripts folder at the front of sys.path. Import studio as s. All objects remain ordinary Blender data. Make custom geometry or nodes whenever appropriate.

```python
import studio as s
o = s.form("Turning", [(0,0),(.03,0),(.04,.02),(.035,.05),(0,.05)],
           lobes=6, asymmetry=.03, relief=.0001, seed=12)
o.data.materials.append(s.material("ceramic", color=(.17,.35,.48), roughness=.28))
s.settle(o, height=0)
s.area("Window", (-.21,-.15,.29), (0,0,.03), 5, .16, height=.27)
s.camera((.11,-.23,.14), (0,0,.03), lens=60, fstop=8)
```

- form takes an ordered radial profile from lower pole to upper pole. Each row has radius and height and may include local fluting amplitude as a radius fraction. Interior radii positive. A returning lip can describe a hollow vessel. Use subdiv, segments and relief to manage memory. Call settle after deformation and rotation. Check underside and gaps. For an open rim, branching skeleton, face or animal, author native topology as needed.
- material accepts wood, stone, metal, glass, liquid, skin, vegetation, ceramic and organic. Override color, roughness, spacing and relief in metres, and weather in [0,1]. Apply scale first. Grain follows local X. Adjust the growth axis, UVs and measured response. These are starting values for Principled, never a measured BRDF. Use thickness for refraction. Keep procedural detail below the silhouette scale.
- landscape(width=8,steps=48,plants=55,seed=8) returns editable terrain, water and sedges. Thermal erosion, slope selection, depth absorption and periodic wind are approximations. Water ripples are animated shape keys. haze(container,extinction=.035,anisotropy=.2) expects an empty closed volume mesh. simulate(obj,kind="ACTIVE",mass=1,friction=.5,bounce=.1) supports PASSIVE and SOFT. Verify solver scale, collision mesh and step size before baking. No fluid simulation or wind coupling is inferred.
- The optional builder reads cup.json's structure. Each object uses box dimensions, profile with optional form arguments, or curve points [x,y,z,radius_multiplier] plus radius. Use at, degrees, seat, material, physics, and motion arrays of [frame,location,angles_degrees]. Lights accept area arguments and camera accepts camera arguments. Optional terrain uses landscape arguments. Set preview false to save without rendering. Avoid large untrusted specs.
- Run scripts/live.py from Blender's Text Editor in a trusted scene. In 3D View open Sidebar → Studio3D. Select an editable object, save A, change a value, save B and recall either. The panel uses native transforms, editable Principled inputs, depth of field, lighting, gravity, output settings and applicable dynamics. Linked sockets stay connected. Presets persist with the file as two scene properties. Recall on the same object and material. Re-run the script after reopening, never enable automatic scripts for this.

## Interpreting a cycle

The evaluated viewport audit tests winding, volume, loose topology, boundary edges, sampled framing and triangle surface candidates. Self-overlap is bounded by face_limit (default 60000 per mesh, 250000 total). Dense or instanced geometry, touching surfaces, boundary edges of intentional sheets and render-only modifiers require review.

Automatic moves are for a static, unparented, unconstrained editable subject on a level support. Default max_move_m is 0.2. Explicit bracket values are relative EV offsets limited to ±4. Default gap_tolerance is 0.0001 m, luma_tolerance 0.02 and clip_limit 0.005 of pixels. Rendered PNGs are read back into Blender as linearized display values. The scene display transform remains part of this proxy. Contact and exposure costs are divided by tolerances. Regressions in clipping and material exposure are guarded. Minor luma variation up to a quarter tolerance is allowed for an improved contact. Journal entries record costs, hypotheses, excluded trials and selected state. Two unsuccessful trials trigger a stop if no remaining exposure direction is promising. Use max_trials, seconds and external --timeout to bound work. The source stays untouched. After interruption read journal.json, reopen the selected named blend in a new output directory and verify hashes and render settings. Reassess geometry or lighting on failure. There is no automatic acceptance of image quality.
