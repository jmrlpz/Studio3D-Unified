# Studio3D Unified

Local tools for editable Blender scenes, photographic reconstruction and validation, with PDev compatibility.

See [portability and local resources](docs/PORTABILITY.md) for offline setup, asset recovery and runtime verification.

Use CPython 3.13 and Node 22.18 or newer. Run Setup.ps1 on Windows or setup.sh on Linux. Install Blender for native operations and FFmpeg for media tools. A separate authorized dependency cache is required for offline setup.

Run studio3d.cmd identity, studio3d.cmd --help and python -B pdev.py --help. The default MCP stdio profile is exposed by studio3d.cmd mcp. See docs/native-first.md for scoped editing.
