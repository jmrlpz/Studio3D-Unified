# Exact-rate delivery proof for a native Blender image sequence

Use the native editor for the actual animation, editability and artistic checks. Use an exact-clock scene audit before rendering when a shot has known landmarks or camera roles. Render a locked PNG sequence. Then package and independently decode-check the deliverable. An FPS label, a correct-looking first frame and an encoder exit of zero do not prove the delivery timing.

~~~powershell
.\.venv\Scripts\python.exe -B -m studio3d.tech_delivery `
  --frames projects/shot/frames --out projects/shot/verified-delivery `
  --fps 24000/1001 --count 28
~~~

The input directory must have exactly the named PNG frames `frame-0000.png` through `frame-0027.png` for that example. Put a virtual loop endpoint outside this directory. Inputs are rehashed after processing and are never modified. The output must not already exist. Bounds: 3–240 frames; even, consistently formatted PNG dimensions up to 1920×1080; FPS 1–120 with small exact integer rational inputs. No default assumption about 30/60 vs a fractional IEEE decimal approximation.

1. **Preflight** length, names, image headers, matching dimensions and raw input hashes before encoding. A gap, unexpected numbered PNG or unsupported cadence is not silently fixed.
2. **Encode** via CPU libx264, lossless in its *normalized YUV420p representation*, at the requested rational rate. This normalization intentionally changes the RGB representation and subsamples chroma, so the claim is not pixel-identical RGB source or HDR.
3. **Verify** via native FFmpeg decode and ffprobe presentation timestamps and exact stream duration. Recompute the decoded frame sequence hashes after the same YUV420p normalization; a different frame order can have perfectly valid timestamps and still fail this gate. Publish `verified.mp4` only on a full pass. Failed attempts retain a `report.json` with why and an unverified video only if one was already created.

This is a short offline, silent SDR/8-bit H.264 **QA/delivery operator**. It does not recover source time codes, prove seam velocity, certify audio/codec compatibility across targets, assess compression-shaped visual differences, run real-time simulation, or assume that photographically plausible framing follows from matching bytes. Existing `film` remains the validation path for its separate, purpose-built audio loop fixture. For production encoders, repeat the proof with codec-specific content tolerance and actual display/audio alignment requirements.

## Reproduce the complementary tool study

Use a new output path and explicitly point to an already provisioned Studio3D Node package installation to load existing Rapier 0.21.0 (no global installation).

~~~powershell
.\.venv\Scripts\python.exe -B examples/tech_dynamics/physical_workflow.py `
  --out projects/paired-physical --rapier-project C:\path\to\provisioned\Studio3D
~~~

The primary fixture is a constrained planar puck impact, computed with Rapier at 120 Hz over 155 steps and baked to an editable Blender scene with a moving camera. The secondary brass gauge pointer follows a separately authored damped spring, not another live Rapier claim. Both render at 384×216 under the same Blender 5.2.2 Cycles CPU policy. The engineering comparison reuses the **same native images** per subject; camera/raster/codec settings and rendering are not attributed to the delivery guard. The direct manual condition deliberately rounds the rational source rate; that defect was planted, not alleged to be Blender's, Legacy PDev's or FFmpeg's default. Match against the locked manifest before encoding; independently decode-check after. Never select arbitrary native frames or ask a library to hide a source timing fault.

The planar contact oracle uses relative displacement and known mass/restitution. Its sleeps-enabled run is a deliberately retained negative control for conservation of a low residual velocity. Disabling sleep is useful for this narrow physical proof, not advice for global runtime optimization. This test makes no comparison of simulation accuracy across Blender, Rapier or game engines.

~~~powershell
$env:STUDIO3D_DELIVERY_TEST_FFMPEG="1"
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -p test_tech_delivery.py -v
~~~
