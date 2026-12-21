# Studio3D Unified

Studio3D Unified is a local toolkit for editable 3D production. This **0.1.0a1 source preview** ships three focused tools: physical-scale surface maps, matched-frame comparison, and a read-only Blender scene inventory. It does not ship the legacy framework, model integrations, or redistributable assets from other projects.

## Install and try it

Use CPython 3.13. Create a virtual environment with `python -m venv .venv`, activate it, and run:

```sh
python -m pip install --require-hashes --only-binary=:all: -r requirements.lock
python -m studio3d surface --spec examples/cover.json --out preview-maps
python -m unittest discover -s tests -v
```

On Windows, use `.venv\Scripts\python.exe` in place of `python` if you do not activate the environment. On Linux or macOS, use `.venv/bin/python`. This version was exercised on Windows; CI describes the additional Python matrix when it runs. Network access is needed for the first dependency install unless compatible wheels have been cached separately.

- **Surface maps:** change the editable JSON zones in physical units. Inspect generated base color, packed ORM, and tangent-space normals. It expects a planar metric UV chart; it does not infer materials, unwrap objects, or compute ambient occlusion.
- **Registered frames:** run `python -m studio3d compare --help`. The inputs must already be aligned. Capture records can check that camera and exposure settings match; the tool does not register images or score photorealism.
- **Native Blender:** install Blender separately. Run `blender --background --disable-autoexec YOUR.blend --python blender_inventory.py -- --out scene-inventory.json`. For map import inside Blender, call `studio3d.surface_blender.new_material(name, directory)` with this checkout on Blender's Python path. It returns a new material rather than modifying an existing one.

## Release scope

Original code is GPL-3.0-or-later. See [LICENSE](LICENSE) and [third-party boundaries](THIRD-PARTY.md). No third-party source, executable, Blender project, model weight, or sample imagery is bundled. This preview does not provide an MCP server. Model-assisted gains, real-time performance and offline installation have not been established for this preview; see [evaluation protocol](BENCHMARKS.md).

See [contributing](CONTRIBUTING.md), [security](SECURITY.md), [roadmap](ROADMAP.md) and [changes](CHANGELOG.md).
