---
name: photorealism
description: Develop, inspect and refine editable 3D scenes, recover work and choose local tools for the current model.
---

Start with the native project and any .photorealism/PROJECT_STATE.md. Preserve protected work. No required setup.

From this skill directory run `python scripts/pdev.py route "your short goal" --probe` on a trusted host. From the distribution root use `python pdev.py` instead. Add --project PATH for a temporary write probe or --capabilities FILE for model abilities. Read just the suggested specialists. Unknown capability stays unknown. If execution is unavailable read ../universal-prompting/SKILL.md.

- New geometry, surfaces, lighting or layout in Blender? Read references/native.md first. Import scripts/studio.py into your own native script for editable profile meshes, physical-scale materials and camera rigs. Keep direct bpy access. Test a small render early.
- Existing scene? Run native audit or native cycle on a copy with explicit subject and target. Correct one cause, compare matched views and keep the best verified revision. Use --help and references/native.md.
- No vision? inspect and clip emit measurements and suggested edits. Send actual images or ordered crops to a visual reviewer. See references/analysis.md. With vision inspect fit and detail, alternate angles and motion. Preserve camera, display transform, time and seed when testing a change.
- After two failures inspect the cause and change method. Keep a recoverable source, exact settings, evidence, blocker and next action. Use stamp for reuse and assess for independent records. Missing visual proof stays unverified. No command certifies realism.

These are optional aids. If your own method is stronger, keep it and verify the result.

The shared registry identifies the required entry point for each result. Run studio3d operations with the provisioned Studio3D launcher in the full checkout. Use pdev.py from this skill for the local native, camera and media subset. A skills-only installation may omit studio3d and optional OpenCV. Avoid applying guesses from a single view.
