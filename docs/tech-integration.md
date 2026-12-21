# Local technical operators

From a provisioned checkout, use `studio3d.cmd tech list` to find the five technical lanes. On other platforms use the provisioned Python and `python -B -m studio3d tech ...`. No server, remote service, paid call, plugin discovery, or framework-wide replacement is involved. Native scene authoring remains optional.

| Operator | Pass it | Result |
|---|---|---|
| materials | Linear card-normalized measurements of a single dielectric at independent angles | Pure JSON fit or hold; never directly edits the scene |
| geometry | Registered mesh/group anchors, calibrated cameras, and a separate witness in a trusted static Blender scene | New derivative with a reversible local shape key only when protected checks pass |
| optics | Measured circular blur at known axial depths under fixed calibrated camera intrinsics | Advisory focus/aperture, or no recommendation |
| environment | Trusted scene, named terrain and rigid prototype, placement bounds and basal probes | New scene, grounded instance collection and placement metrics |
| dynamics | Bounded periodic key observations, held-out samples, event ticks and limits | Motion controls and guard results; optional native evidence |

For a real combined scene rather than five isolated examples, open the [editable ceramic bench and operator runbook](../examples/tech_integrated/README.md). If a plinth shows through terrain, use that runbook’s **support-demo**, not a plant-scatter retry: the failure is insufficient cover or seating, not density.

### First run

```powershell
.\studio3d.cmd tech list
.\studio3d.cmd tech list --query "aperture blur and depth-of-field"
.\studio3d.cmd tech describe optics
.\studio3d.cmd tech validate optics --request examples/tech_optics/native-request.json
.\studio3d.cmd tech run optics --request examples/tech_optics/native-request.json --receipt optics-receipt.json
.\studio3d.cmd tech verify optics --request examples/tech_optics/native-request.json --receipt optics-receipt.json
```

Use `list --query` when you know the symptom but not the operator. It returns literal matched terms and **suggested_not_assessed** or **no_guarded_match**. It never chooses an action, runs an operator, probes assets, or substitutes fabricated observations. For example, `--query "wooden plinth piercing soil cover"` points to the support workflow first, not the vegetation-scatter command. `describe` shows the acquisition requirements, an installed example (if present), the supported CLI arguments, and which `result.status` permits following through. With a structurally valid dry-run, check untested evidence and required flags before launching the real run. Wait for exit and check the written receipt/path before reading fresh images or reports.

Choose new output names for repeat runs. JSON-only materials/optics do not take `--out`. For geometry, environment and dynamics pass `--out NEW_DIR`; verification takes the **existing** derivative directory. Only dynamics supports `--native`. Run `tech run OP --request FILE --dry-run` to see structural validity without launch or output; assets, dimensions, physical identifiability, dependencies and native quality checks are **not** assessed by a schema. A dry-run can therefore pass and a subsequent run correctly decline. Look inside `result.status`, not just the process exit code or outer `status: executed`, for the lane decision.

`list` identifies checked-in schema/implementation files, not working dependencies. `describe` includes the full closed input schema or null if it is not installed. An incomplete lane does not break access to other lanes. An unknown ID or malformed packet is never interpreted as a command, module name or network location. All paths are local and ordinary, not URL/UNC/link/parent-traversal paths. Requests must be finite UTF-8 JSON objects ≤1 MiB, with no duplicate keys. Supply trusted native files only; this is **not a sandbox for hostile Blender data or a concurrent multi-user service**.

### Receipts and cost

An optional new `--receipt FILE.json` records the normalized request and schema digests, local handler source digest, mode, original full result and result digest. For file operators, it also records the sizes and SHA-256 of **every regular file** in the fresh derivative directory. Keep the receipt outside that directory. Verification recomputes the inventory, including unexpected and missing files, with no imports of the chosen handler and no native reexecution. Supply the same `--native` flag on verification. An altered request or handler source invalidates the receipt. Keep an independent trusted copy of the receipt if provenance matters: it is not a signature, exhaustive dependency lock, source-scene identity check, or artistic judgment. For source/evaluation evidence use the lane report as well.

The whole-tree receipt is intentionally opt-in; ordinary runs do not hash large .blend outputs. Limits: 512 entries, 12 directory levels, 512 MiB total regular-file data, 8 MiB receipt. If a result is too large for this optional receipt, the operator’s own derivative remains intact. Use its native evidence. Inventory and description do not load NumPy, PIL, jsonschema, Blender or the render engine.

### Reproduce integration checks

```powershell
python -B -m unittest discover -s tests -p test_tech_registry.py -v
```

The integration suite checks cold lazy imports through the CLI, unchanged legacy calculator output, incomplete installations, invalid and duplicate JSON, bounded local paths, no-write dry runs, unchanged/changed receipts and altered/extra output files. Once optics is present it also independently constructs a 1.6 m, f/2.8 aperture cone at new depths, checks recovery and perturbs one withheld observation by +5 px: the recommendation must be vetoed without moving the fitted parameters. These are correctness controls, not a photorealism or model-performance claim.
