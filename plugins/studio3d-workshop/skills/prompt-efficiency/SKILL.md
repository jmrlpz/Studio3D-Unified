---
name: prompt-efficiency
description: Convert broad visual goals into compact implementation prompts, bounded reasoning, reusable skills and concise state handoffs.
---

# Prompt and usage efficiency

For two-file task record use `pdev.py init --lean` with existing project. See the coordinator for paths. If unavailable, use a short task contract.

Extract the goal, protected behavior, scope, references, acceptance evidence, target hardware and budget. Prefer one short task contract over repetitive adjectives. Ask for a needed detail only when it changes the implementation materially; otherwise state a safe assumption and proceed. Use relevant skills, not every skill.

For routine changes, use the existing build and targeted files; avoid repository-wide exploration. Persist concise decisions and evidence in project state, link rather than duplicate logs, and refresh only stale facts. Run deterministic parsing, packaging, file comparisons and summaries with scripts. Do not reread huge outputs or render full-length videos for every iteration.

Use lightweight reasoning for asset lists, import conversions and packaging; increase effort for difficult architecture, physical optics and unresolved defects. If model/agent switching is unavailable, apply the same bounded workflow rather than claiming to change model settings. Delegate only when explicitly authorized and where the host actually supports delegation; isolate file ownership and validate merged results. No promises of fixed token savings: compare actual usage or elapsed work on equivalent tasks when available.

Contract format: Objective / Scope / Protect / Evidence / Budget / Deliver. Stop after accepted evidence or a documented blocker; avoid duplicative tests. See coordinator `templates/TASK.md` and `references/usage-budget.md` for examples.
