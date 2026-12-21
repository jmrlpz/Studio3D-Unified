#!/usr/bin/env bash
set -euo pipefail
root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
py="$root/.venv/bin/python"
if [ ! -x "$py" ]; then printf '%s\n' 'Run bash setup.sh first.' >&2; exit 3; fi
exec "$py" -c 'import sys;sys.path.insert(0,sys.argv.pop(1));from studio3d.__main__ import main;sys.exit(main())' "$root" "$@"
