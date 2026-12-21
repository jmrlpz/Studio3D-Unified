# Tool integration: native first, MCP for scoped discovery

**Evidence:** `Studio3D-Benchmarks/Tool-Workflow-Evaluation/integration/`, relative to Documents. Source and raw records are separate from the headline comparison. This is a controlled engineering experiment with one author and known ground truth, not an independent model benchmark.

## Reproduce without installation or global changes

```powershell
python -B examples/tool_integration/run.py --installation "PATH_TO_VETTED_REFERENCE_PROJECT/integration" --out "fresh mcp trial"
python -B -m unittest discover -s tests -p test_tech_mcp_intake.py -v
node examples/tool_integration/browser_audit.mjs "PATH_TO_EXISTING_STUDIO3D_RUNTIME" "fresh mcp trial" "fresh browser readback" "PATH_TO_EXISTING_CHROME"
```

Use the provisioned Studio3D Python and two free CPU threads. The existing reference project's installed bridge must match the exact audited source/package. The main script opens only newly authored trusted local fixtures; it never opens that reference project's original workshop. Source hashes, operator replies, coordinates, actual Cycles CPU pairs and editable derivatives are retained. Do not copy the pinned third-party source as part of delivery. No render-cloud integrations, generation, telemetry route, ordinary upstream startup, external network, arbitrary script over MCP, or persistence. No additional installation, global registration or use of the user's browser profile. The experiment checks declared two-tool stdio surface, actual scene/item queries, folder scope and source identity. It is not an exhaustive security or network-isolation audit.

## Compared conditions

- **A, direct native:** inspect names, sample four actual basal vertices by native downward rays, translate if all four hit. This intentionally small conventional baseline is not a limit on what direct bpy can implement.
- **D, external MCP:** unmodified existing two-tool read-only wrapper over upstream `BlenderConnection`, using package 2.6.7, pinned upstream `4cae3ff6fd797c89a04a954a27f837d7dbcebc78`, add-on protocol 22 and MCP SDK 1.29.0; no edit attempted. Upstream scene summary is the first ten objects and two-decimal local origins; filtered item queries recover names, not calibrated geometry.
- **E, hybrid:** take explicit exact names from D, check them against a direct native reopen and observed source hash, then run Unified's existing whole-footprint support guard on a fresh editable derivative. Independently ray-test 441 regular sub-footprint points from the actual saved file. The added intake helper only binds scoped names and refuses incomplete/ambiguous item results; it cannot invoke MCP or update a scene.

Locked native stills: Blender 5.2.2 LTS, Cycles CPU, two threads, 256×192, 24 samples, seed 31, AgX. Save both wide and low contact cameras. Bounds, roles, source geometry and independently recorded held cases are specified by the authored fixture. Do not interpret this early engineering screen as a convincing-photorealism result.

| Case | A native-only small baseline | D standalone MCP | E hybrid + native guard |
|---|---|---|---|
| Quartz gauge on a continuous deck | 4.500 mm floating → fitted near 0; 441/441 support reads | Found named gauge/deck even though gauge was outside first 10; the local origin is too coarse for the physical decision | Accepted; reopened near 0; same geometry state within 1 µm. Render direct vs hybrid MAE 0.000203 hero / 0.000468 low angle (8-bit code values, not pixel-exact) |
| Cobalt head over a slotted saddle | Four corners touch after correction, but 63/441 independent interior rays still have no hit | Names only; no surface/coverage measurement | Held for incomplete support, source intact, no hybrid derivative. Do not claim that an unchanged held case improves visual quality |

**Why switching is useful:** in an already open trusted scene, scoped MCP is a low-risk way to choose a named object from an interactive inventory. If the scene is already known and has a direct Blender process, it adds overhead without new physical evidence. Switch to native evaluated geometry and the relevant guard for any actual measurement or write. The guard, not MCP itself, detects the slot. No universal architecture change, mandatory dependency or editing endpoint is justified.

**Measured timing:** bridge start→ready 0.84–0.89 s; SDK initialize 0.59–0.67 s (setup boundary distinct); warm filtered item calls 26–27 ms median across eight calls per role. Direct in-process native filter 7–13 µs median across 25 calls per role, excluding explicit native reopen (9–13 ms) and its process startup. They are different scopes, not model productivity ratios. The two-case rerun used the same CPU installation; no tokens, active creative work, GPU, peak RAM/VRAM, or frontend FPS were measured.

**Preserved setup failures:** the first native metrology check wrongly expected exact equality of independently measured floats. This is retained as `mcp-vs-native-01/REJECTED.md`; fresh complete run `mcp-vs-native-02/report.json`. The prepared Playwright browser revision was absent without install; explicit fallback to the existing Chrome 159.0.8154.108 with Playwright 1.66.1 worked in offline isolated headless mode (`playwright-evidence-02/report.json`). Waiting for image decode produced byte-decoded pixel-identical board captures with the fixed browser viewport; deliberately invalid image bytes were held. This is preview-readiness/visual evidence capture, not WebGPU or engine performance.

**Evidence map:** `mcp-vs-native-02/{quartz,saddle}/{comparison.png,Workshop.blend,Direct-four-corners.blend,mcp-protocol.json,role-intake.json,native-readback.json}`; `quartz/Hybrid-guarded.blend` exists, `saddle/Hybrid-guarded.blend` does not. `pixel-readback.json` records PNG comparisons; read exact file locations and per-tool stage walls in `mcp-vs-native-02/report.json`. No external service and no alternate scene or application profile had access to the fixture.
