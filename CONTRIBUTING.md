# Contributing

This is a source preview pending license and publication review. Please do not submit proprietary files, third-party assets without documented redistribution rights, secrets, personal information or copyrighted code you cannot contribute. Until an approved LICENSE is present, prefer reproducible bug reports and discussion of changes rather than assuming a contributor license applies.

## Start with a small reproducible issue

Include the exact commit/runtime identity, platform and host versions, command, expected and actual result, and minimal synthetic input. Remove private paths and credentials from logs. Security reports follow SECURITY.md, not public issues.

## Proposed development workflow

1. Read AGENTS.md, START-HERE.md, README.md and the relevant technical document.
2. Use a fresh branch and a fresh output directory. Preserve source scenes and protected constraints.
3. Make the smallest relevant change. Include an automated regression test or explain why a native/visual check is needed.
4. Run the complete Python 3.13 unit-test discovery, and report counts and skips. For Node or Blender changes, report actual build/native verification separately.
5. For visual or performance claims, include matched views, baseline, hardware, configuration, limitations and any regression.
6. For any new library, code or asset, document exact origin, version, license, notice requirements and whether it is actually included.

Do not merge or publish release artifacts while a material release gate remains unresolved.
