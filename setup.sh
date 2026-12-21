#!/usr/bin/env bash
export npm_config_update_notifier=false
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
offline=0; core=0
for arg in "$@"; do case "$arg" in --offline) offline=1;; --core-only) core=1;; *) echo "Usage: bash setup.sh [--offline] [--core-only]" >&2; exit 2;; esac; done
if ((offline)); then
 if ! compgen -G 'vendor/python/*.whl' >/dev/null; then
  printf '%s\n' 'Offline setup requires the separately provisioned, authorized vendor/python wheel cache.' >&2
  exit 3
 fi
 if ((!core)) && ! compgen -G 'vendor/npm/*.tgz' >/dev/null; then
  printf '%s\n' 'Full offline setup requires the separately provisioned, authorized vendor/npm cache.' >&2
  exit 3
 fi
fi
py=${STUDIO3D_PYTHON:-python3.13}
if [ ! -x .venv/bin/python ]; then "$py" -m venv .venv; fi
.venv/bin/python -I -c 'import sys;sys.exit(0 if sys.version_info[:2] == (3,13) else 1)'
pipargs=(--isolated --disable-pip-version-check --no-input install --require-hashes --only-binary=:all:)
if ((offline)); then pipargs+=(--no-index --find-links vendor/python); fi
.venv/bin/python -m pip "${pipargs[@]}" -r requirements.lock
if ((core)); then printf '%s\n' 'Core installed. Full browser/physics setup omits --core-only.'; exit; fi
node -e 'const [a,b]=process.versions.node.split(".").map(Number); if(a<22||(a===22&&b<18))process.exit(1)'
npmargs=(--cache .npm-cache --ignore-scripts --no-audit --no-fund)
if ((offline)); then
 for pkg in ./vendor/npm/*.tgz; do npm cache add "${npmargs[@]}" --offline "$pkg"; done
 npmargs+=(--offline)
fi
npm ci "${npmargs[@]}"
npm run build --ignore-scripts
.venv/bin/python -m studio3d doctor || printf '%s\n' 'Some host tools are not ready. See START-HERE.md. Core remains available.' >&2
