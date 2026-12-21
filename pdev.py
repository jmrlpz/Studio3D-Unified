"""Convenience entry point for the source distribution."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent/"plugins"/"studio3d-workshop"/"skills"/"photorealism"/"scripts"))
import runpy
import os
if os.getenv("STUDIO3D_EXPECT_RUNTIME") or Path(__file__).with_name("runtime-manifest.json").exists():
    import studio3d

if __name__ == "__main__":
    runpy.run_path(str(Path(sys.path[0])/"pdev.py"), run_name="__main__")
