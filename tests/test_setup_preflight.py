"""Source-only clones must fail offline before creating an environment."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]

@unittest.skipUnless(shutil.which("bash"), "Bash is not installed")
class OfflinePreflight(unittest.TestCase):
    def test_no_wheel_cache(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            shutil.copyfile(ROOT / "setup.sh", root / "setup.sh")
            result = subprocess.run(["bash", "setup.sh", "--offline", "--core-only"],
                                    cwd=root, capture_output=True, text=True, timeout=10)
            self.assertEqual(result.returncode, 3)
            self.assertIn("vendor/python", result.stderr)
            self.assertFalse((root / ".venv").exists())

    def test_full_offline_without_npm_cache(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            shutil.copyfile(ROOT / "setup.sh", root / "setup.sh")
            cache = root / "vendor" / "python"
            cache.mkdir(parents=True)
            (cache / "placeholder.whl").touch()
            result = subprocess.run(["bash", "setup.sh", "--offline"],
                                    cwd=root, capture_output=True, text=True, timeout=10)
            self.assertEqual(result.returncode, 3)
            self.assertIn("vendor/npm", result.stderr)
            self.assertFalse((root / ".venv").exists())
