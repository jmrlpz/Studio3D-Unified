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


POWERSHELL = shutil.which("pwsh") or shutil.which("powershell") or shutil.which("powershell.exe")

@unittest.skipUnless(POWERSHELL, "PowerShell is not installed")
class WindowsOfflinePreflight(unittest.TestCase):
    def _run_missing_cache(self, core_only):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            script = root / "Setup.ps1"
            shutil.copyfile(ROOT / "Setup.ps1", script)
            args = [POWERSHELL, "-NoProfile", "-NonInteractive", "-File", str(script), "-Offline"]
            expected = "vendor/python"
            if core_only:
                args.append("-CoreOnly")
            else:
                cache = root / "vendor" / "python"
                cache.mkdir(parents=True)
                (cache / "placeholder.whl").touch()
                expected = "vendor/npm"
            result = subprocess.run(args, cwd=root, capture_output=True, text=True, timeout=30)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(expected, result.stdout + result.stderr)
            self.assertFalse((root / ".venv").exists())

    def test_no_wheel_cache(self):
        self._run_missing_cache(True)

    def test_full_offline_without_npm_cache(self):
        self._run_missing_cache(False)
