# Fresh local dependency check

Use a clean checkout and its own new environment, package folders and build.
The documented Linux entry is `bash setup.sh --offline`. It needs a Python
3.13 installation that can create a venv with pip, Node 22.18 or newer, and
the exact `vendor/python` wheels and `vendor/npm` tarballs. The source
checkout alone is not an offline bundle. `python3.13 -B tools/local_resources.py`
checks the full manifest; missing optional fixture/study files are separate
from missing package bytes. Do not replace private files with simulations
to make that check green.

## Verified Linux fallback for a host without ensurepip

In the cloud check, the default script stopped before dependency installation
because the host CPython lacked ensurepip. A separate, cache-assisted run
verified all 26 package-cache entries against `docs/local-resources.json`,
then built from their prefetched local bytes. No older environment or installed
Node modules were reused. The 20 other local resources were not restored or
verified in this checkout. If `uv` is already installed and the matching
package archives are legitimately available, the verified dependency steps are:

```sh
uv venv --offline --no-cache --python "$(command -v python3.13)" .venv
uv pip install --offline --no-index --find-links vendor/python --require-hashes \
  --only-binary :all: --no-cache --link-mode copy -r requirements.lock \
  --python .venv/bin/python
uv pip check --offline --no-cache --python .venv/bin/python

export npm_config_update_notifier=false
for archive in ./vendor/npm/*.tgz; do
  npm cache add --cache .npm-cache --offline --ignore-scripts --no-audit --no-fund "$archive"
done
npm ci --cache .npm-cache --offline --ignore-scripts --no-audit --no-fund
npm run build --ignore-scripts
bash studio3d.sh identity --json
```

These commands use the locks and explicitly avoid package-index/network
resolution, automatic npm audits and dependency install scripts. They prove
a **cache-assisted Linux dependency install**, not an archive delivery or a
successful run of the default setup script on that host. The browser, Blender
and FFmpeg are external host prerequisites; a pinned Chromium used for an
optional SwiftShader experiment is not an npm dependency of Studio3D.
Windows Blender 5.2, RTX hardware rendering and a complete portable package
remain separate checks.
