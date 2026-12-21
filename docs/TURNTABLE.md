# Controlled turntable video

Use a trusted local MP4 or MOV, one upright open vessel against a plain, contrasting background. Capture exactly one constant-speed clockwise revolution viewed from above. Start on the front, rotate to the right view at one quarter, omit the repeated endpoint and lock camera, lighting, scale and exposure. Use a near-level long lens. Supply 8–240 equally timed frames in a multiple of eight. For arbitrary footage use pdev.py clip and manual camera analysis.

~~~powershell
rtk proxy .\.venv\Scripts\python.exe -B -m studio3d.turntable --clip turn.mp4 --height-m .20 --out projects\from-turn
~~~

Optionally add --check-diameter-m with an independent measurement. FFprobe checks the decoded presentation clock. FFmpeg extracts only eight PNGs. Two profiles determine elliptical sections. The other six can veto construction if any mean absolute projected width error exceeds 2% of height or its 95th percentile exceeds 4%. No tuning against reserved frames. Inspect turntable.json and [the model reports](TRACE.md). Exit 1 holds a reconstruction. Inspect both source and output. This verifies consistency of outline widths only. Timing cannot prove the rotation, direction, viewpoint or identity. Symmetric or static footage can be ambiguous. Rendering assumptions remain provisional.

To reproduce a synthetic input in a fresh folder with Blender on PATH, use the following commands. The source has editable animation, a 200 mm height, and a 134 by 100 mm midsection. The reconstructed derivative is static.

~~~powershell
rtk proxy blender -b --factory-startup --disable-autoexec -t 4 --python-exit-code 1 -P examples/trace_turntable.py -- projects/turn
rtk proxy .\.venv\Scripts\python.exe -B -m studio3d.tech_delivery --frames projects/turn --count 24 --fps 24 --out projects/movie
rtk proxy .\.venv\Scripts\python.exe -B -m studio3d.turntable --clip projects/movie/verified.mp4 --height-m .2 --check-diameter-m .134 --out projects/solve
~~~
