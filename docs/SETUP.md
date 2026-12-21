# Installation and troubleshooting

See [release validation](RELEASE-VALIDATION.md) for tested versions and gaps. Start with a clean, writable source checkout. Install 64-bit CPython 3.13. Blender, Node/npm, browser and FFmpeg are separate host prerequisites depending on the features needed.

## Core

Windows (existing user script execution policy):

```powershell
.\Setup.ps1 -CoreOnly
.\studio3d.cmd identity
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -v
```

Linux:

```bash
bash setup.sh --core-only
bash studio3d.sh identity
.venv/bin/python -B -m unittest discover -s tests -v
```

If the Python interpreter is not discovered, set STUDIO3D_PYTHON to its executable path. The setup uses requirements.lock, verifies package hashes, and requires wheel distributions. It does not require administrative access. The intended Python version is 3.13, not 3.12.

## Optional web and offline setup

Run setup without CoreOnly / --core-only to install locked Node packages and compile the web runtime. Node.js 22.18 or newer is required. A locally installed browser with WebGL2 is required for browser proof; setup does not download a browser. Blender discovery can be overridden by STUDIO3D_BLENDER, browser discovery by STUDIO3D_CHROME. FFmpeg/ffprobe on PATH are used for media operations.

Offline mode is **not available from the source-only repository alone**. It requires separately authorized, complete local dependency caches in vendor/python and (full setup) vendor/npm. With both available, use Setup.ps1 -Offline or bash setup.sh --offline. Do not fall back to networking silently. Verify the cache and the receipts before using them. A private installation may use the local resource manifest; public users should install via the locks rather than depend on a private checkout.

## MCP and troubleshooting

For a local stdio MCP client, use the full .venv interpreter path, working directory at the checkout root and arguments ["-m", "studio3d", "mcp"]. The default profile exposes read-only lookup and calculations; it does not authorize rendering or edits.

Run studio3d.cmd doctor or bash studio3d.sh doctor. Missing Blender, a GPU, a browser or media tools may cause a nonzero capability result while core operations remain available. Optional OpenCV/relative depth workflows require compatible separately installed packages and explicitly authorized weights; they are not covered by core setup.

Record exact interpreter, renderer, command, dependency lock and exit status for reproducible error reports. Do not auto-run embedded Blender scripts or overwrite a trusted source scene. A separately packaged release must pass clean offline/online installation and native functional checks before qualification.
