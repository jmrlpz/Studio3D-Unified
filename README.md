# Studio3D Unified

Studio3D Unified is a local toolkit for AI-assisted, editable 3D production. It combines optional planning, measurement, procedural tools, and evidence checks with native Blender authoring. Use native tools directly when they are more appropriate; the framework does not replace artistic judgment.

> **Source preview — not a stable release.** Publication-readiness, source provenance, licensing and platform qualification are in progress. No project-wide open-source license is granted yet. Do not assume that every example, dependency, or historical evaluation asset can be redistributed.

## What it does

- **Plan and measure:** capability-aware routing, typed scene and task schemas, geometric calculations, and explicit producer/reviewer handoffs.
- **Build and refine:** editable native Blender operations, bounded assemblies, localized material authoring, and scoped edits that preserve source files.
- **Recover and inspect:** calibrated photo/stereo/video measurement, fit and correction proposals, and comparison images; unknown geometry remains unknown.
- **Verify:** runtime identity, evidence receipts, checkpoints, and independently reviewable visual and technical acceptance.
- **Integrate:** a local, read-only stdio MCP discovery/calculation profile; rendering and edits remain explicit CLI/native actions.

See [architecture](docs/ARCHITECTURE.md), [native-first workflow](docs/native-first.md), and [adaptive workflow](docs/adaptive-workflow.md).

## Start from the source checkout

Prerequisites: 64-bit CPython 3.13; Git; Node.js 22.18+ with npm for the web build; Blender for native operations; FFmpeg/ffprobe for video; Chromium/Chrome/Edge for browser proof. The host tools are not included. There is no mandatory LLM, external API, or model download.

Windows PowerShell, from the repository root:

```powershell
.\Setup.ps1 -CoreOnly
.\studio3d.cmd identity
.\studio3d.cmd --help
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -v
```

Linux shell, from the repository root:

```bash
bash setup.sh --core-only
bash studio3d.sh identity
bash studio3d.sh --help
.venv/bin/python -B -m unittest discover -s tests -v
```

Run setup without CoreOnly / --core-only for the Node build. The default setup fetches locked dependencies; offline setup needs an authorized separately provisioned wheel/tarball cache, not present in this source repository. Use [setup and troubleshooting](docs/SETUP.md) for details. The CLI has no requirement for a Git repository once the source is available.

## Try it safely

- `python -B -m studio3d tech brief --query "floating plants"` (using the project's environment) returns optional guidance.
- Read [assembly lab](docs/assembly-lab.md), [surface authoring](docs/production-surface-authoring.md) and [adaptive workflow](docs/adaptive-workflow.md) for bounded examples.
- For an MCP client, use the absolute path to the project's Python environment as its command, the repository root as its working directory, and arguments `-m studio3d mcp`. On Windows clients that support command files, the launcher can also be used with the argument `mcp`. Discovery and calculations are read-only, not arbitrary code execution.

Author scenes in separate output folders; use trusted source assets; avoid running embedded Blender scripts. Keep camera, lighting and protected components consistent for matched comparisons.

## Compatibility and evidence

The intended runtime is CPython 3.13 and the documented native target is Blender 5.2. Node and browser validation are optional. [Support matrix](docs/SUPPORT.md) explains scope; [release validation](docs/RELEASE-VALIDATION.md) separates demonstrated checks from unverified claims. The [independent evaluation protocol](docs/adaptive-evaluation.md) defines paired trials and blinded review. It is not itself trial evidence. No model tier is claimed universally superior with this toolkit, and no public benchmark result should be inferred from development tests or unavailable historical evidence.

## Development

Start with [contributing](CONTRIBUTING.md), [security reporting](SECURITY.md), [roadmap](ROADMAP.md), and [provenance](PROVENANCE.md), and [preliminary third-party inventory](docs/THIRD-PARTY-INVENTORY.md). Respect the rights of the project and dependencies. A stable release will only be issued after the published release gates are satisfied.
