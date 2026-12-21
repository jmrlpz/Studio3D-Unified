# Operating Studio3D

Run from the provisioned source folder. Replace PROJECT with a new project folder. Run --help on a command for its options. Each accepts --json and --dry-run. Dry runs describe the operation without executing it. Exit codes are 0 for completed operation, 1 for a failed quality gate, 2 for invalid input, 3 for unavailable capability, 4 for budget or busy resource, 5 for an internal error and 130 for interruption. A completed capture can contain failed checks. Use evaluate for a gate exit code.

## File mode

```powershell
.\studio3d.ps1 init --project PROJECT
.\studio3d.ps1 render --project PROJECT
.\studio3d.ps1 next --project PROJECT
.\studio3d.ps1 submit --project PROJECT --task-id TASK_ID --base base --response reply.json
.\studio3d.ps1 run --mode files --project PROJECT
.\studio3d.ps1 evaluate --project PROJECT
.\studio3d.ps1 compare --project PROJECT
.\studio3d.ps1 package --project PROJECT --out Selected.zip
```

Supply the generated task.json and optionally its joint crop to the worker. Save the reply object alone. Use the actual task_id and base_revision. Inspect and plan show history and remaining work. After interruption use resume --project PROJECT. Rollback --to base restores the original while retaining best. Use rollback --to best to return. Resume --limits limits.json accepts explicit increases to attempts, seconds or tokens. Reserve disk and VRAM through reserve_mib and vram_free_mib. Paid spend stays zero. Guards are admission checks, not hard OS quotas. Never change quality gates to pass.

## Local or replay

```powershell
.\studio3d.ps1 doctor --endpoint http://127.0.0.1:8080/v1 --model LOCAL_ID
.\studio3d.ps1 run --mode local --project PROJECT --endpoint http://127.0.0.1:8080/v1 --model LOCAL_ID
.\studio3d.ps1 run --mode replay --project PROJECT
.\studio3d.ps1 benchmark --suite paired --arm files --seed 627 --out Packets
.\studio3d.ps1 benchmark --suite paired --arm score --seed 627 --answers evidence\Freebuff --out Rescore
```

Select one run mode per fresh project. A local llama.cpp-compatible server must be started separately. No redirects, remote origins or automatic cloud fallback. The optional --vision sends a local diagnostic crop after a probe. For paired local evaluation use --arm local with --endpoint and --model. Add --calculators --bind to measure named-input tool use. Files mode emits separate workers/A and workers/B prompts. Keep answers separate in A/ANSWERS.json and B/ANSWERS.json mapping task names to objects. For extended trials use TASK-1.json through TASK-3.json per arm instead. Never give workers the evaluator or historical results during a blind trial.

Use search with a symptom, schemas --out for definitions, calculate for arithmetic, register for a locked mask and normalized landmark comparison, film for the loop and compose for new objects. Patch accepts only operator-reviewed limited web/app.ts diffs and runs a static type check without executing the candidate. The optional mcp command exposes lookup, operators and calculate through stdio. No service is registered.

## New in Portable 1.1.0

After setup, rehearse native and registered checks on fixtures. Native audit defaults to read-only. --fix orient or --fix seat emits candidate.blend only for explicitly named compatible meshes. Do not substitute the derivative until you verify both photos and geometry. Use a separate support mesh, not the object itself.

~~~powershell
.\studio3d.ps1 native --blend projects/Orrery/workshop.blend --out projects/Orrery-Native
.\studio3d.ps1 critique --image projects/Orrery/hero.png --reference projects/Orrery/hero.png
.\studio3d.ps1 study prepare --case SheenChair --out projects/Lighting
.\studio3d.ps1 study files --case SheenChair --out projects/Lighting
~~~

Study case names: WaterBottle, BarramundiFish, Lantern, SheenChair. Omit --case to work on all four. Workers receive only their packet's input.png and request.json. Save an answer.json in each worker packet using exactly a gains array of five numbers in the range 0 to 2.5. The file and local-HTTP paths are alternatives. Outputs preserve failed/missing replies as statuses. Scoring re-renders replies from the operator-side scene with both cameras; use score then judge to create a blind board and separate blind key, not an artistic endorsement. A local endpoint can be supplied explicitly for an unverified opinion.

~~~powershell
.\studio3d.ps1 study score --case SheenChair --out projects/Lighting
.\studio3d.ps1 study judge --case SheenChair --out projects/Lighting
.\studio3d.ps1 relight --blend projects/Lighting/SheenChair/set/studio.blend --reference projects/Lighting/SheenChair/target/view-0.png --mask projects/Lighting/SheenChair/set/matte-0.png --cameras Hero --lights Window Strip Edge Bounce Skylight --out projects/Refit --steps 3
~~~

Relight changes only energy for named static, independent local lights. Existing camera projection/scene geometry are locked. Use the same camera, size, render transform and exposure for the registered target; a linear response assumption is at its most reliable under Standard with unclipped, matched inputs. A second locked control requires a second camera and --control reference. Approved candidates must beat repeat noise without a clipping/full-frame/control regression, and visual review stays pending. Repeat the same invocation with --select best or an accepted index to restore that prior result. No external lighting optimizer or perception model is necessary.
