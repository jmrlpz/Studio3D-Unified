import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from studio3d.adaptive_evidence import observe


def make_clip(path, flash):
    width, height, fps, frames = 128, 80, 12, 16
    raw = bytearray()
    for i in range(frames):
        for y in range(height):
            for x in range(width):
                v = 27 + (x*11)//width
                if (x-14-i*3)**2 + (y-49)**2 <= 36:
                    v += 21
                if flash and i == 6 and 80 <= x < 96 and 10 <= y < 20:
                    v = 212
                raw.extend((v, v+6, v+12))
    subprocess.run([
        "ffmpeg", "-nostdin", "-v", "error", "-f", "rawvideo", "-pixel_format", "rgb24",
        "-video_size", f"{width}x{height}", "-framerate", str(fps), "-i", "pipe:0",
        "-an", "-c:v", "libx264rgb", "-threads", "1", "-preset", "ultrafast", "-qp", "0",
        "-n", str(path),
    ], input=raw, check=True, timeout=15)


class AdaptiveEvidenceTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()

    def output(self, name):
        p = self.root / name
        p.mkdir()
        return p

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),
                         "public MP4 detector needs local ffmpeg and ffprobe")
    def test_exact_seeded_frame_and_region_no_flags_in_matched_clean(self):
        clip, clean = self.root / "seed.mp4", self.root / "clean.mp4"
        make_clip(clip, True)
        make_clip(clean, False)
        out = self.output("out")
        result = observe(clip, {"image": {"status": "available"}}, out)
        json.dumps(result, allow_nan=False)
        self.assertEqual(result["status"], "observed")
        self.assertEqual(result["presentation"], "timestamped_images")
        self.assertEqual(result["summary"]["qualified_count"], 1)
        a, = result["observations"]
        self.assertEqual(a["frame_index"], 6)
        self.assertAlmostEqual(a["time_seconds"], 6/12, places=6)
        self.assertEqual(a["region"]["grid_xy"], [5, 1])
        self.assertEqual(a["region"]["bbox_xyxy_px"], [200, 24, 240, 48])
        self.assertEqual(a["correction"]["status"], "review_only")
        self.assertIn("peak_neighbors", result["artifacts"])
        for path in result["artifacts"].values():
            self.assertFalse(Path(path).is_absolute())
            self.assertTrue((out / path).is_file())
        b = observe(clean, None, self.output("control"))
        self.assertEqual(b["presentation"], "timestamped_measurements")
        self.assertEqual(b["status"], "observed")
        self.assertEqual(b["observations"], [])
        self.assertEqual(b["summary"]["qualified_count"], 0)

    def test_direct_opt_in_permits_original_without_claiming_it_was_seen(self):
        clip = self.root / "seed.mp4"
        clip.write_bytes(b"not decoded on direct handoff")
        out = self.output("out")
        with patch("studio3d.continuity.run", side_effect=AssertionError("must not decode")):
            result = observe(clip, {"video": True, "prefer_direct_video": True}, out)
        self.assertEqual(result["status"], "direct")
        self.assertFalse(result["inspected"])
        self.assertEqual(result["observations"], [])
        self.assertIsNone(result["region"])
        self.assertEqual(list(out.iterdir()), [])

    def test_non_video_and_missing_inputs_have_no_invented_region(self):
        image = self.root / "image.png"
        image.write_bytes(b"not a real PNG")
        out = self.output("out")
        result = observe(image, None, out)
        self.assertEqual(result["status"], "unsupported")
        self.assertIsNone(result["region"])
        self.assertEqual(observe(self.root / "missing.mp4", None, out)["status"], "unavailable")
        self.assertEqual(list(out.iterdir()), [])

    def test_nonempty_output_never_overwritten(self):
        out = self.output("out")
        guard = out / "guard.txt"
        guard.write_text("original")
        with self.assertRaisesRegex(ValueError, "empty directory"):
            observe(self.root / "unknown", None, out)
        self.assertEqual(guard.read_text(), "original")


if __name__ == "__main__":
    unittest.main()
