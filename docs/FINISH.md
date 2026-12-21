# Diagnose missing reflections and surface errors

Use trusted, self-contained local projects. First run a display observation using a folder containing 1.png, 2.png and request.json. The JSON can be as small as the following.

~~~json
{"object":"Dial","train":[1,2],"fps":24}
~~~

~~~powershell
rtk proxy .\studio3d.cmd search "shiny part lost its highlights"
rtk proxy .\studio3d.cmd finish --request C:\Capture\request.json --out C:\Review\take1 --dry-run
rtk proxy .\studio3d.cmd finish --request C:\Capture\request.json --out C:\Review\take1
rtk proxy .\studio3d.cmd finish --request C:\Capture\request.json --out C:\Review\take1 --reuse
~~~

Use up to 48 ordered PNGs, 32–2048 px per side. Supply foreground alpha or set mask to true and include mask-1.png etc. (white on subject). For opaque isolated images up to 960 px the measurement path tries border-based separation. Review inferred masks. Omit fps when the observations are not evenly timed. Seconds are relative to the first supplied index. Dark patches, bright paint, reflections and moving lights can look alike. Ask for bracketed, fixed-response exposures and a gray patch. The tool does not infer a physical BRDF or light rig from a single image.

## Native correction

For a registered scene, match the Blender frame numbers exactly. Supply the relative source path and disjoint reserved frames. This example requires 1.png, 3.png, 5.png, 7.png and the corresponding masks.

~~~json
{"schema":"Finish.v1","object":"Bezel","source":"desk.blend","slot":0,"mask":true,"train":[1,5],"hold":[3,7],"fps":24}
~~~

Use 2–6 training and 2–12 reserved frames. Change view and source angle or width on the reserved frames. Preserve project camera, color management, exposure, resolution and light animation. Mask the visible editable surface with a narrow margin. Transparent plates also have a silhouette check. Opaque registration remains the operator's responsibility.

Use Blender 5.2, full-frame Cycles previews, 64–768 px per side at 100%, ≤32 samples with locked seed, packed images and fonts, no library links, compositor, movies or simulation caches. Mesh must have a local direct Principled surface with unlinked base color, metallic and roughness. A hold requests a simpler derivative. Preserve procedural and animated surfaces rather than flattening them. Work from self-contained previews. Blender auto-execution is disabled but this is not an untrusted file sandbox.

Six initial swatches compare diffuse and metal behavior. Training may add two pigment and roughness proposals and three saturation brackets. Optional controls replaces the sweep with one to six explicitly approved alternatives, e.g. a list containing {"rgb":[0.45,0.32,0.12],"metal":0.9,"rough":0.23} in linear socket units. A control cannot override the quality veto. Each native pass has a five-minute ceiling. Use --dry-run for the upper render count. The participant supplies intent and registration. Software selects and checks a proposal. Human review owns visual acceptance.

Inspect report.json, observations.json, inspect.json, training.json, freeze.json and held.json as available. Comparison strips show reference, baseline, proposal and 3× absolute difference. Status verified means the chosen trial passed regional, spill and reserved-frame gates plus structural readback and one repeated render. Use selected.blend only after visual review. Rejected returns 1 with source bytes restored, hold returns 1 with no authorized derivative, missing Blender returns 3 with observations. An invalid request normally returns 2. A diagnostic omits edits. Existing directories are never overwritten. --reuse verifies local content hashes for completed runs of this implementation, without rerendering. It is neither a signature nor a way to resume a partial sweep. Keep the original and rejected evidence.

## Temporal triage

Use studio3d continuity --clip shot.mp4 --out NEW for 3–240 frame MP4 or MOV under 128 MiB. FFmpeg and ffprobe are required. The basic method detects transient return toward the surrounding image. OpenCV, if installed, warps neighbors to the center frame first. Compare --basic in a different directory. Read events.png and timeline.json. Check the identified raster cell against original frames before editing. Rapid motion, disocclusion, dropped frames and reflections can produce false signals. A low peak does not establish stable playback.
