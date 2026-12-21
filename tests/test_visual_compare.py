import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from PIL import Image


class VisualCompare(unittest.TestCase):
    def test_discovery(self):
        from studio3d.skills import route
        self.assertEqual(route('matched crops')[0]['operation']['command'], 'compare')

    def test_capture_and_regions(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            image = Image.new('RGB', (8, 4))
            image.save(root/'a.png')
            image.paste('white', (0, 0, 4, 4))
            image.save(root/'b.png')
            pose = [int(i % 5 == 0) for i in range(16)]
            record = dict(scene_id='desk', camera_to_world=pose, size_px=[8, 4],
                          horizontal_fov_deg=42, exposure_ev=0, time_seconds=0,
                          seed=1, samples=4, renderer_id='cycles', lighting_id='key')
            for label in ('a', 'b'):
                png = root/f'{label}.png'
                record.update(render_id=label, png_sha256=hashlib.sha256(png.read_bytes()).hexdigest())
                (root/f'{label}.json').write_text(json.dumps(record))
            cmd = [sys.executable, '-B', 'pdev.py', 'compare', '--baseline', root/'a.png',
                   '--revised', root/'b.png', '--out', root/'result', '--captures',
                   root/'a.json', root/'b.json', '--region', 'target', '0', '0', '4', '4',
                   '--region', 'protected', '4', '0', '8', '4']
            moved = pose.copy()
            moved[3] = 1
            for field, value in [('horizontal_fov_deg', 43), ('camera_to_world', moved),
                                 ('time_seconds', 1), ('png_sha256', 'wrong'), ('lens_mm', 70)]:
                with self.subTest(field=field):
                    (root/'b.json').write_text(json.dumps({**record, field:value}))
                    result = subprocess.run(cmd, capture_output=True)
                    self.assertEqual(result.returncode, 2, result.stderr)
                    self.assertFalse((root/'result').exists())
            (root/'b.json').write_text(json.dumps(record))
            regions = json.loads(subprocess.check_output(cmd))['regions']
            self.assertEqual(regions['target']['mae_rgb_0_255'], 255)
            self.assertEqual(regions['protected']['mae_rgb_0_255'], 0)
