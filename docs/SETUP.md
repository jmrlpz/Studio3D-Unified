# Installation and troubleshooting

[Current runtime, installation, capabilities and release gates](RECONCILIATION.md). Run `studio3d.cmd identity` before production.

Run from a new checkout. Keep a short writable path with several GiB free for full tests. Use 64-bit CPython 3.13 for the locked runtime. Existing installations need no online updates. Run commands under the user's existing script policy.

~~~powershell
rtk proxy powershell.exe -NoProfile -File .\Setup.ps1 -Offline
rtk proxy .\studio3d.cmd doctor
rtk proxy .\.venv\Scripts\python.exe -B -m unittest discover -s tests -v
~~~

Use -CoreOnly to omit npm and browser builds. Linux x86-64 with glibc 2.27+ and Python 3.13 can use bash setup.sh --offline [--core-only] and bash studio3d.sh. Linux was not retested here. Offline wheels target Windows and Linux x86-64 only. Windows full mode uses Node 22.18+ with npm, an installed Chrome or Chromium and WebGL2. Host apps stay external. Set STUDIO3D_BLENDER or STUDIO3D_CHROME in the current shell to correct discovery. Blender 5.2 LTS is the verified native target. Use FFmpeg and ffprobe on PATH for video. Drop --offline only when intentionally using package registries. npm scripts are restricted during dependency installation.

If PowerShell script execution is unavailable, provision core without policy changes.

~~~powershell
rtk proxy py -3.13 -m venv .venv
rtk proxy .\.venv\Scripts\python.exe -m pip --isolated --disable-pip-version-check --no-input install --require-hashes --only-binary=:all: --no-index --find-links vendor/python -r requirements.lock
~~~

The compatibility CLI can also run with just the standard library for routing and bookkeeping. Its optional inspect, clip, pose and stereo workflows use a host interpreter with NumPy and OpenCV. This machine's Python 3.15.2 has both. See optional-dependencies.json. Normal Studio3D invocation uses .venv and never imports the host OpenCV installation automatically. A missing jsonschema on the system interpreter means use the launcher for the full suite. Use python -B pdev.py route --probe for an explicit host check. Missing video tools, a GPU or a browser may cause doctor to return 3 while core calculations remain usable. A busy renderer returns 4. Wait for the active job and retry unchanged.

[Plugin and skill modes](PLUGIN.md) support the registered marketplace and project or user skills. The command studio3d.cmd mcp exposes read-only tools over stdio. Set a client's command to the absolute launcher path and arguments to ["mcp"]. On a client without cmd file support use the full .venv interpreter path, working directory at the checkout root and arguments ["-m","studio3d","mcp"]. Lookup, operators, calculate and fit_plan accept JSON. Rendering and edits require explicit CLI or native calls.

For a full clean check stage intended files in Git and run python -B tools/verify_install.py NEW_CHECK_DIRECTORY. It exports the index into temporary storage without Git metadata, installs offline and verifies host discovery, the six skill profiles, native build, mesh, GLB, browser and physics. Test fixture ZIP round trips use temporary files only. No release packaging is part of installation.
