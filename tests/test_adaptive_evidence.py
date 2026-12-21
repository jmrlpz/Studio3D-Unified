import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image

from studio3d.adaptive_evidence import observe
from studio3d.adaptive_plan import plan
from studio3d.base import digest


def make_clip(path, flash, *, vfr=False):
    width, height, fps, frames = 128, 80, 12, 18 if vfr else 16
    flash_frame, cell_x, cell_y = (11, 7, 7) if vfr else (6, 5, 1)
    raw = bytearray()
    for i in range(frames):
        for y in range(height):
            for x in range(width):
                v = 27 + (x*11)//width
                if (x-14-i*3)**2 + (y-49)**2 <= 36:
                    v += 21
                if flash and i == flash_frame and x // 16 == cell_x and y // 10 == cell_y:
                    v = 212
                raw.extend((v, v+6, v+12))
    subprocess.run([
        "ffmpeg", "-nostdin", "-v", "error", "-f", "rawvideo", "-pixel_format", "rgb24",
        "-video_size", f"{width}x{height}", "-framerate", str(fps), "-i", "pipe:0",
        # In 1/12 second input ticks, insert an extra two-tick hold before #8.
        *(["-vf", r"setpts=PTS+if(gte(N\,8)\,2\,0)", "-fps_mode", "passthrough"] if vfr else []),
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
        self.assertEqual(result["schema_version"], 1)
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

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),
                         "public MP4 detector needs local ffmpeg and ffprobe")
    def test_variable_timestamp_and_planner_routes_match(self):
        flash, clean = self.root / "alt-flash.mp4", self.root / "alt-clean.mp4"
        make_clip(flash, True, vfr=True)
        make_clip(clean, False, vfr=True)
        hashes = digest(flash), digest(clean)
        profiles = (
            ("direct", {"prefer_direct_video": True, "video": {"status": "available"}},
             "direct", "original_input"),
            ("image", {"prefer_direct_video": True, "video": "unavailable", "image": True},
             "compensated", "timestamped_images"),
            ("text", {"prefer_direct_video": True, "video": {"status": "experimental"}, "image": False},
             "structured", "timestamped_measurements"),
        )
        events = []
        for name, profile, expected_step, presentation in profiles:
            with self.subTest(name=name):
                steps = {s["id"]: s["route"] for s in plan("Inspect a reference.", profile)["route"]["steps"]}
                self.assertEqual(steps["inspect_motion"], expected_step)
                a = observe(flash, profile, self.output(name+"-flash"))
                b = observe(clean, profile, self.output(name+"-clean"))
                self.assertEqual(a["presentation"], presentation)
                self.assertEqual(b["presentation"], presentation)
                self.assertEqual(b["observations"], [])
                if name == "direct":
                    self.assertFalse(a["inspected"])
                    self.assertFalse(b["inspected"])
                    continue
                event, = a["observations"]
                self.assertEqual(event["frame_index"], 11)
                self.assertAlmostEqual(event["time_seconds"], 13/12, places=6)
                self.assertNotAlmostEqual(event["time_seconds"], 11/12, places=3)
                self.assertEqual(event["region"]["grid_xy"], [7, 7])
                self.assertEqual(event["region"]["bbox_xyxy_normalized"], [.875, .875, 1., 1.])
                self.assertEqual(event["correction"]["status"], "review_only")
                self.assertIn("cause", event["inference"]["unknowns"])
                events.append((event["frame_index"], event["time_seconds"], event["region"]))
        self.assertEqual(len(events), 2)
        self.assertEqual(events[0], events[1])
        self.assertEqual((digest(flash), digest(clean)), hashes)

    def test_direct_opt_in_permits_original_without_claiming_it_was_seen(self):
        clip = self.root / "seed.mp4"
        clip.write_bytes(b"not decoded on direct handoff")
        out = self.output("out")
        with patch("studio3d.continuity.run", side_effect=AssertionError("must not decode")):
            result = observe(clip, {"video": True, "prefer_direct_video": True}, out)
        self.assertEqual(result["status"], "direct")
        self.assertEqual(result["schema_version"], 1)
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
        self.assertEqual(result["schema_version"], 1)
        self.assertIsNone(result["region"])
        self.assertEqual(observe(self.root / "missing.mp4", None, out)["status"], "unavailable")
        self.assertEqual(list(out.iterdir()), [])

    def test_missing_real_decoder_path_never_promotes_declared_video(self):
        from studio3d.base import Missing

        clip = self.root / "seed.mp4"
        clip.write_bytes(b"no decoder available")
        out = self.output("out")
        # Also check that video available without explicit opt-in is not direct.
        with patch("studio3d.continuity.invoke", side_effect=Missing("Missing ffprobe")):
            result = observe(clip, {"video": True}, out)
        self.assertEqual(result["status"], "unavailable")
        self.assertEqual(result["schema_version"], 1)
        self.assertIn("ffprobe", result["reason"])
        self.assertEqual(result["observations"], [])
        self.assertIsNone(result["region"])
        self.assertEqual(list(out.iterdir()), [])

    def test_still_measurement_only_and_direct_path_follow_plan(self):
        image = self.root / "plate.png"
        Image.new("RGB", (48, 32), (255, 128, 32)).save(image)
        for profile, expected in (({}, "compensated"), ({"image":True}, "direct")):
            with self.subTest(expected=expected):
                steps = {s["id"]:s["route"] for s in plan("Inspect a plate.", profile)["route"]["steps"]}
                self.assertEqual(steps["inspect_still"], expected)
                out = self.output(expected)
                result = observe(image, profile, out)
                if expected == "direct":
                    self.assertFalse(result["inspected"])
                    self.assertEqual(list(out.iterdir()), [])
                    continue
                self.assertEqual(result["status"], "observed")
                measurement, = result["observations"]
                self.assertEqual(measurement["measurement"]["fraction_with_channel_at_or_above_254"], 1)
                self.assertIsNone(measurement["region"])
                self.assertIsNone(measurement["time_seconds"])
                self.assertEqual(measurement["inference"]["label"], "none")
                self.assertIn("Encoded extrema are not exposure proof", result["scope"])
                data = json.loads((out / result["artifacts"]["still_critique"]).read_text())
                self.assertEqual(data["source_sha256"], digest(image))

    def test_nonempty_output_never_overwritten(self):
        out = self.output("out")
        guard = out / "guard.txt"
        guard.write_text("original")
        with self.assertRaisesRegex(ValueError, "empty directory"):
            observe(self.root / "unknown", None, out)
        self.assertEqual(guard.read_text(), "original")


if __name__ == "__main__":
    unittest.main()
