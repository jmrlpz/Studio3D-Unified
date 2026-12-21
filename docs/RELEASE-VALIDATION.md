# Release validation

Status: **not release-qualified**.

Audit baseline: GitHub main commit `6e92e132a22a712dc8d72dfa3d5a0e67dcd3dd5c`, 2026-12-21.

| Check | Result and scope |
|---|---|
| Source inspection | 454 of 455 files checked against Git blob hashes; a documentation file returned inconsistent bytes through the connector. Not a complete exact checkout. |
| Linux Python 3.13.5 core discovery | 149 collected, 139 passed, 10 skipped, 0 failures/errors in the available interpreter environment. Installed Python dependencies did not match the entire hash-locked set; this is not a clean locked installation qualification. |
| Python 3.12.16 | Not supported: 149 collected, 120 passed, 8 failed, 11 errored, 10 skipped; failures include use of Python 3.13 path APIs. |
| Host tools detected | Blender 4.3.2, Node 24.24.0, FFmpeg 7.1.6; browser and GPU unavailable to this audit. Blender 5.2 target, Windows, browser build, full optional tests and packaging remain unqualified. |
| GitHub CI at baseline | Only recorded run did not pass; no job log exposed through the connection. The baseline workflow also failed local YAML parsing at the unquoted pip command containing a colon. The corrected workflow parses; execution is pending. |
| Review candidate | 153 collected, 141 passed, 12 skipped, 0 failures/errors in the available Linux Python 3.13.5 environment; includes two passing Bash source-only preflight tests and two skipped PowerShell preflight tests because PowerShell is unavailable. A clean venv attempt failed because python3.13-venv/ensurepip is unavailable; locked online setup is unverified. The CI candidate now also runs Node-dependent GLB/runtime tests after npm provisioning. |
| Stable release | None. |

A test skip is not a pass. Historical development records may refer to private or unavailable fixtures; they are not public reproducibility evidence. Record all new test commands, exact environment, artifact digests, limitations and outcomes before claiming a release is stable.

Run the core suite with the project environment: `python -B -m unittest discover -s tests -v`. Follow [setup](SETUP.md), [support](SUPPORT.md), [independent evaluation](adaptive-evaluation.md), and [roadmap](../ROADMAP.md).
