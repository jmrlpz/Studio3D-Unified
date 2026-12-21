---
name: release-engineering
description: Package recoverable game builds, cinematic exports and source handoffs with targeted regression checks and evidence.
---

# Release engineering

For verified ZIP use `pdev.py package` with explicit relative allowlist. See the coordinator for paths. If unavailable, exclude unlicensed inputs.

Inspect existing build and export commands, dependency lockfiles, target platform and prior release conventions. Reuse working paths, do not replace them because of preference. Establish a baseline commit and protect unrelated changes. Build only requested configurations; run targeted tests and required integration smoke checks.

Validate launch, controls, configuration, save/load or timeline/rewind, media decode, resolution switching and output encoding as applicable. Check actual packaged output on target platform if available; record unverified platform/hardware explicitly. Keep release and debug artifacts distinct. Ensure redistribution rights for assets and runtimes; do not include credentials, caches, temporary data or unrelated files.

Package using an explicit allowlist. Coordinator `package` creates a ZIP and SHA256 manifest from named project-relative files/directories, rejects unsafe paths/symlinks and obvious credential paths. Inspect archive members and test extraction. Include README, run instructions, licenses, known limitations, commit, build commands and measured evidence. A successful archive does not establish a successful game launch.
