# SPDX-License-Identifier: GPL-3.0-or-later
from pathlib import Path
import json
import subprocess
import sys
import tempfile
import unittest

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]


class Workflows(unittest.TestCase):
    def run_cli(self, *args, check=True):
        return subprocess.run([sys.executable, "-B", "-m", "studio3d", *map(str, args)],
                              cwd=ROOT, capture_output=True, text=True, check=check)

    def test_surface_preview_and_non_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "maps"
            args = ("surface", "--spec", "examples/cover.json", "--out", out)
            self.assertEqual(json.loads(self.run_cli(*args, "--dry-run").stdout)["status"], "planned")
            self.assertFalse(out.exists())
            built = json.loads(self.run_cli(*args).stdout)
            self.assertEqual(built["status"], "built")
            for name in built["files"]:
                with Image.open(out / name) as image:
                    image.verify()
            before = (out / "receipt.json").read_bytes()
            self.assertNotEqual(self.run_cli(*args, check=False).returncode, 0)
            self.assertEqual(before, (out / "receipt.json").read_bytes())

    def test_compare_already_aligned_images(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            before, after = root / "a.png", root / "b.png"
            image = Image.new("RGB", (12, 10))
            image.save(before)
            image.putpixel((2, 2), (255, 255, 255))
            image.save(after)
            out = root / "comparison"
            self.run_cli("compare", "--baseline", before, "--revised", after, "--out", out)
            self.assertGreater(json.loads((out / "comparison.json").read_text())["whole_image"]["mae_rgb_0_255"], 0)

    def test_version(self):
        self.assertEqual(self.run_cli("--version").stdout.strip(), "0.1.0a1")
