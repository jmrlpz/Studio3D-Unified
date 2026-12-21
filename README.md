# Studio3D Unified

Studio3D Unified is an **early-stage, open-source toolkit for Blender artists and developers**. It helps with three specific jobs: making material maps from editable measurements, checking what changed between two renders, and inspecting a Blender scene without modifying it. It runs locally and does not require an AI account or API key.

[Download the alpha source and checksum](https://github.com/jmrlpz/Studio3D-Unified/releases/tag/v0.1.0-alpha.1) · [Report an issue](https://github.com/jmrlpz/Studio3D-Unified/issues) · [Ask a question](https://github.com/jmrlpz/Studio3D-Unified/discussions)

## What works today

| Tool | Good for | What it doesn't do |
| --- | --- | --- |
| **Surface maps** | Describe scuffs, contact wear, and material transitions in metres on a flat UV chart. Outputs base color, packed occlusion/roughness/metalness, and an OpenGL normal map. The Blender helper creates a new editable material. | No automatic UV unwrapping, material inference, or ambient occlusion calculation. The occlusion channel is neutral. |
| **Matched-render comparison** | Produce a side-by-side board and JSON measurements for two already aligned PNGs. Check named regions and, with capture records, spot mismatched settings. | No automatic image alignment or judgment of artistic quality. |
| **Blender scene inventory** | Save a read-only JSON report of an editable .blend file, including scene objects, assignments, mesh counts, and evaluated bounds. | Not a topology, collision, or rendering validator. |

The public alpha is deliberately small. It is not a Blender UI add-on, standalone renderer, or automated 3D generator. It does not include the legacy framework, an MCP server, model integrations, or bundled third-party assets.

## Try a surface example

Download and extract the source ZIP. Install **CPython 3.13**, then create and activate a virtual environment from the source folder:

```sh
python -m venv .venv
```

On Windows PowerShell, activate with `.\.venv\Scripts\Activate.ps1`. On Linux or macOS, use `source .venv/bin/activate`. If activation is blocked, use the virtual environment's Python executable directly rather than changing your system policy.

```sh
python -m pip install --require-hashes --only-binary=:all: -r requirements.lock
python -m studio3d surface --spec examples/cover.json --out preview-maps
```

Open `preview-maps` to inspect the three PNGs, the source specification, and a receipt. Change a wear zone in a copy of `examples/cover.json`, then run again with a new output folder. Dependencies are downloaded separately unless you have a compatible wheel cache.

For render comparison, run `python -m studio3d compare --help`. To inspect a scene, install Blender separately and run:

```sh
blender --background --disable-autoexec YOUR.blend --python blender_inventory.py -- --out scene-inventory.json
```

To import generated maps into Blender, put this checkout on Blender's Python path and call `studio3d.surface_blender.new_material(name, directory)`. It returns a new material for you to assign.

## What has been verified

- **Windows and Ubuntu:** the Python smoke tests passed in [GitHub Actions](https://github.com/jmrlpz/Studio3D-Unified/actions/runs/50907433545).
- **Blender 5.2.2 LTS on Windows:** the maps were packed into an editable material, a small Cycles CPU image rendered, and the saved scene reopened for inventory.
- **Not established:** macOS support, fully offline installation, GPU or real-time performance, independent adoption, or that using Studio3D improves an AI model's output. See the [evaluation protocol](BENCHMARKS.md).

## Contribute

The most useful feedback is a small, shareable example from a real Blender workflow: what you tried, what worked, and where the tool got in your way. See [contributing](CONTRIBUTING.md), the [roadmap](ROADMAP.md), and [security reporting](SECURITY.md).

Original code is [GPL-3.0-or-later](LICENSE). [Third-party dependencies](THIRD-PARTY.md) install separately under their own terms.
