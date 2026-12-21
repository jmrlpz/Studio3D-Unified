# Local installation and resources

Use the Studio3D-Unified checkout as the working root. The launchers use the environment beside the launcher and load the package in that checkout. The root PDev launcher uses the bundled workshop scripts. Use the marketplace in this checkout and keep existing skill junctions pointed at its workshop directories.

Run `studio3d.cmd identity --json` to check the root, Python, Blender, checkpoint and source digest. Start the read-only MCP profile with `studio3d.cmd mcp`. An operator can start the separate scoped editing profile from the same checkout using the instructions in [native-first.md](native-first.md). A global MCP registration is optional.

## Files kept local

[The local resource manifest](local-resources.json) lists each file, its intended relative location, purpose, size and SHA-256 digest.

- `vendor/python` and `vendor/npm` provide the verified offline cache. Use Setup.ps1 with -Offline or setup.sh with --offline. Normal online setup uses dependency locks and does not need this cache.
- `examples/tech_geometry` and `examples/tech_environment` contain editable native fixture inputs. The orrery sample provides a Blender source and a GLB for playback.
- `examples/study-assets` contains optional local study models. Their upstream notices and attribution stay beside the examples under `examples/third-party`. Historical assignments and controls remain in private benchmark storage.

Run `python -B tools/local_resources.py` to verify all local files. To restore missing files, add `--restore-from` and pass the path of the preserved local repository that contains the source checkpoint in the manifest. Use the canonical checkout itself if it retains that history, or use the verified private backup. Restoration checks the digest and requires an unused destination. GitHub clones need the private recovery source only for these optional local assets and the offline cache.

## System tools

Keep CPython 3.13, Node and npm, Blender, FFmpeg and the browser installed through their normal system installers. The project environment and generated browser build stay inside the checkout. Choose a different Python with STUDIO3D_PYTHON, Blender with STUDIO3D_BLENDER, and Chromium with STUDIO3D_CHROME. Optional OpenCV and depth estimation require compatible packages and separately acquired model weights. No older Studio3D checkout or independent reconstruction bridge is required for these tools.

Validate changes locally, then synchronize accepted checkpoints with private GitHub main. Keep historical refs, local resources, credentials and benchmark controls out of pushes.
