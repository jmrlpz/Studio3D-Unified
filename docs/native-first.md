# Native production and reversible edits

For protected details and reproducible comparisons see [visual direction](visual-direction.md).

Use your preferred native tools. For an authorized image or clip, record its hash, frame times, dimensions and rights. Separate observed edges, camera evidence and light direction from inferred depth and unknown back surfaces. Author an editable scene, lock a comparison view and inspect a second angle. Keep the runtime export separate. Choose a measured correction only when it resolves a visible problem.

Run `studio3d.cmd tech brief --query "floating plants"` for optional guidance. The read-only MCP server offers native_brief and runtime_info alongside lookup, operators, calculate and fit_plan. Use CLI scene, make, native, finish and recover for production. They can read files, launch Blender or write outputs and remain outside discovery.

Only an operator authorizing one local trusted scene may start this separate stdio process from the repository root.

```powershell
.\.venv\Scripts\python.exe -I -c "import sys,runpy;sys.path.insert(0,'.');runpy.run_module('studio3d.scoped_light',run_name='__main__')" --source Original.blend --output NewEdit --light Key --minimum 20 --maximum 80
```

Its sole tool stage_area_energy takes expected_w and requested_w. Use a static, unshared AREA light and a fresh destination. The source stays intact. To roll back, reopen the source. Inspect readback.json and the derivative. Checks cover selected scene properties, not every possible datablock. A failed save may leave a partial directory. Keep it for diagnosis and use a fresh grant.
