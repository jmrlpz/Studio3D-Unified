"""Local production tools for editable 3D work."""
VERSION = "2.1.0"

# Enforce sealed exports and optional operator pins even on direct Python imports.
import os as _os
from pathlib import Path as _Path
if _os.getenv('STUDIO3D_EXPECT_RUNTIME') or (_Path(__file__).resolve().parents[1]/'runtime-manifest.json').exists():
    from .runtime import guard_runtime as _guard
    _guard()
