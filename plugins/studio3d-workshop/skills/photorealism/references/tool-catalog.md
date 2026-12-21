# Tool and asset catalog (optional integrations)
These are upstream links, not installed or vendored dependencies. Confirm versions, permissions, platform support and licenses before use. Do not install the full catalog. No credentials or automatic network calls are required by this plugin.

| Tool | Role | Upstream |
|---|---|---|
| Blender | asset editing, Python, offline renders | https://www.blender.org/ |
| Blender MCP | optional interactive agent access to Blender | https://github.com/ahujasid/mcp-for-blender |
| Unreal | high-end native runtime, cinematic tooling | https://www.unrealengine.com/ |
| Unity | runtime, HDRP/URP | https://unity.com/ |
| Godot | open-source native runtime | https://github.com/godotengine/godot |
| Three.js | web renderer | https://github.com/mrdoob/three.js |
| Babylon.js | alternate web engine | https://github.com/BabylonJS/Babylon.js |
| postprocessing | Three.js effects; verify backend | https://github.com/pmndrs/postprocessing |
| Rapier | physics engine | https://github.com/dimforge/rapier/tree/master/typescript |
| Playwright | browser tests and captures | https://github.com/microsoft/playwright |
| Poly Haven | scans, HDRI, textures; check license | https://polyhaven.com/ |
| ambientCG | PBR materials; check license | https://ambientcg.com/ |
| Fab | commercial/free assets; per-asset terms | https://www.fab.com/ |
| Sketchfab | models; verify download and license | https://sketchfab.com/ |
| OpenAI skills | official reusable agent workflows | https://github.com/openai/skills |
| OpenAI plugins | official plugin examples | https://github.com/openai/plugins |

## Optional Blender MCP setup
Review the upstream README and trust boundary before installing. Current upstream uses `mcp-for-blender`; older builds may use different names. Install the matching add-on and server using upstream instructions (including `uvx mcp-for-blender install-addon` if appropriate for your version), enable the add-on in Blender and start its local connection. Configure Codex using its documented MCP setup with the matching pinned server command. No MCP configuration is auto-registered by this bundle; the user controls access. Confirm server tool listing, read-only scene inspection, then a scratch-scene operation. Never run unreviewed code from assets or enable a public listener. If unavailable, use background Blender Python or existing engine APIs.

## Acquisition checklist
Search narrow asset categories first; capture candidate links, preview quality, exact rights, size/format, and required modifications. Download only selected assets with approval when needed. Record original and derivative hashes, source URL, license, author, attribution and redistribution status. Do not treat a repository license as an asset license. Do not bundle unlicensed third-party content.
## Bundled local entry points

scripts/pdev.py supports profile selection through route, log, inspect, clip, stereo, native and assess alongside the v1 commands. See native.md and analysis.md. The separate installer profiles control which skill folders are copied. Optional integrations include existing Blender, browser engines, Playwright and Godot. No third-party editor or bridge is installed. Depth Anything V2 Small requires a user-supplied, hash-checked ONNX conversion and runtime. See [upstream license distinctions](https://github.com/DepthAnything/Depth-Anything-V2#license). No large model license is inferred from the code license. The original Rapier JS repository is archived.

Review the executable, version, project and data paths before enabling any local integration. A Flask or MCP server is unnecessary here. A connected Blender editor can execute supplied code. Review telemetry, service terms, billing and host permissions independently before enabling external tools.
