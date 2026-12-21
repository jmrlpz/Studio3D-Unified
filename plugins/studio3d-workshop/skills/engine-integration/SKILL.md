---
name: engine-integration
description: Choose or integrate Unreal, Unity, Godot, Three.js/WebGPU, Blender or custom rendering tools and troubleshoot capability gaps.
---

# Engine integration

For usable local paths use `pdev.py route` with --probe and optional --blender. See the coordinator for paths. If unavailable, use current engine natively.

Identify engine version, renderer/backend, platform and existing build pipeline. Do not migrate an existing engine without a documented gap and explicit scope. For greenfield projects compare editor/tool access, deployment, target hardware, team capabilities, license, asset pipeline and required visuals. Use one primary renderer; Blender can author assets or offline reference imagery independently.

Consult the installed engine docs and actual project configuration before using features; do not invent APIs or assume support. For Unreal verify project settings and GPU support for Nanite, Lumen and virtual shadow maps; inspect pass stats. For Unity distinguish HDRP/URP and package versions; for Godot distinguish Forward+/Compatibility/Mobile. For Three.js distinguish WebGLRenderer/WebGPURenderer and supported postprocessing/material pathways. For custom engines inspect shader color pipeline, scene units, resource lifetime and GPU debug tools before rewriting.

If Blender MCP is available, first perform a read-only scene query and safe scratch-object test; use approved calls only. Otherwise use Blender background Python on a copy; inspect actual renders. No external installation or network access without appropriate permission. Prefer pinned versions, official upstream instructions and a minimal smoke test. See `../photorealism/references/engine-playbooks.md` and `tool-catalog.md` when available. Record tool availability, invocation and observed results rather than claiming integrations exist.
