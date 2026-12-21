# Architecture and transfer boundaries

[Current runtime, installation, capabilities and release gates](RELEASE-VALIDATION.md). Run `studio3d.cmd identity` before production.

The shared capability registry lives at plugins/studio3d-workshop/skills/photorealism/references/routes.json. Rows specify the entry point, command, inputs, returned evidence, trigger terms and fallback. The compact CLI search and read-only MCP lookup rank registry terms and skill summaries. Assist and pdev.py route use the same rows and return a short plan with capability declarations and evidence requirements. Request --challenge and return the response via --answers FILE for a small spatial, instruction and recovery probe. Probe results only cover that response. Unknown competence remains unknown.

| Default profile | Path |
|---|---|
| 0, text only | Manual handoff with measurable dimensions and an execution requirement |
| 1, vision only | Image critique and ranked corrections for a native operator |
| 2, execution only | Structured image, geometric, camera and timing evidence. Independent image review remains required |
| 3, execution and still vision | Matched frames, native crops, uncertainty-directed sampling and alternate views |
| 4, advanced temporal agent | Direct native access with optional corrective operators and failure checks |

These defaults are advisory. Set execution, filesystem, vision, video, spatial, reasoning, adherence, autonomy, recovery, tools, mcp, native, rendering, gpu, memory_ok, programming and tool_reliability individually to true, false or null. Set context_tokens to a positive integer. Small contexts receive a single skill. Explicit host probes test temporary writes, Blender, NVIDIA memory and FFmpeg. Physical presence of a tool cannot certify reasoning or artistic judgment.

Studio3D owns the typed Scene, Edit, worker contracts, project SQLite revisions, budget checks and rollback. These are optional bounded workflows. Fit.v1 is a separate request for native derivatives. PDev's lean .photorealism files and milestone journal remain compatible with existing native and engine projects. Never interpret a blockout's axis-aligned contacts as a measured mesh intersection. Use a named native Blender audit for topology, contact and winding. Use procedural helpers for surfaces and scenes, calibrated stereo for rectified pairs, pose for geometric registration, clip for uncertain temporal analysis, and relight for independent source energies. No mandatory conversion of native files.

Each stage owns its data. The studio3d launcher routes assist to the standard-library dispatcher. Its own typed calculators, measurement and native adapters live beside the package. Blender scripts import bpy in the host process. npm supplies the browser runtime, validation and optional WASM simulation. Preserve direct bpy, GLSL, TypeScript, GDScript or native code when it covers more of the task. The assessment path distinguishes execution, integrity, reference, physical, visual, functional and performance. Use interactive=true in a review record to require functional evidence. A visual pass requires an independent, vision-capable reviewer and decoded images. The tool verifies declarations and hashes. Reviewer identity, correctness and authenticity still need human scrutiny.

Use no external endpoints by default. Historical loopback-only worker transport is retained for explicit developer use. It has no role in the independent experiments and starts no server. Hosted generation, external judging and model orchestration are excluded. Open only trusted native projects. Disabling auto-execution is one control and supplies no process sandbox.
