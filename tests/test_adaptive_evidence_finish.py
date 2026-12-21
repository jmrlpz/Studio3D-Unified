import json
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

from studio3d.adaptive_evidence import inspect_finish_pair
from studio3d.base import digest, write


def _fixture(root, *, candidate=False, change_camera=False):
    """Synthetic trusted-receipt shape for negative gate tests; not native proof."""
    root.mkdir()
    scene = root / "scene.json"
    scene.write_bytes(b'{"synthetic_test":true}\n')
    (root / "workshop.blend").write_bytes(b"synthetic fixture does not assert actual Blender reopening")
    readback = {"setup": "fresh-process, autoexec disabled", "blender_version": "synthetic"}
    write(root / "readback.json", readback)
    projections = {
        "upright": {
            "hero": [[.462973, .403315, .40], [.536880, .789898, .45]],
            "alternate": [[.459180, .393091, .36], [.540747, .821865, .41]],
        },
        "base": {
            "hero": [[.292016, .243112, .38], [.711494, .505404, .51]],
            "alternate": [[.263593, .219279, .33], [.723839, .491500, .46]],
        },
    }
    write(root / "bounds.json", projections)
    captures = {}
    rng = np.random.default_rng(40922)
    for i, name in enumerate(("hero", "alternate")):
        eye = 2+i + (0.1 if change_camera and name == "alternate" else 0)
        captures[name] = {
            "camera_world_matrix": [[1,0,0,eye],[0,1,0,0],[0,0,1,0],[0,0,0,1]],
            "width":256,"height":192,"pixel_aspect":[1,1],
            "lens_mm":48,"camera_clip_m":[.001,100],
            "projection":"PERSP","sensor_mm":[36,24],"sensor_fit":"AUTO","sensor_shift":[0,0],
            "frame":1,"key":{"position_m":[0,0,4], "power_w":9},
            "sky":[.17,.20,.23],"device":"CPU","engine":"CYCLES","samples":24,"seed":37,
            "denoising":True,"adaptive_sampling":False,"exposure":0,"color_transform":"AgX",
            "look":"None","gamma":1,
        }
        pixels = np.full((192,256,3), 100+i*10, dtype=np.uint8)
        if candidate:
            pixels = rng.integers(0,256,(192,256,3),dtype=np.uint8)
        Image.fromarray(pixels).save(root / f"{name}.png")
    write(root / "captures.json", captures)
    hashes = {p.name: digest(p) for p in root.iterdir()}
    write(root / "receipt.json", {
        "schema_version":1,"observed_backend":"blender-cycles-cpu","comparison":True,
        "finish":{"kind":"brushed_metal","asset_id":"upright"} if candidate else None,
        "scene_sha256":digest(scene),"hashes":hashes,"captures":captures,"native":readback,
    })


class AdaptiveFinishEvidenceTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.control = self.root / "control"
        self.candidate = self.root / "candidate"
        self.out = self.root / "out"
        self.out.mkdir()
        _fixture(self.control)

    def test_bound_camera_mismatch_is_rejected_before_crop_metrics(self):
        _fixture(self.candidate, candidate=True, change_camera=True)
        result = inspect_finish_pair(self.control, self.candidate, self.out)
        self.assertEqual(result["status"], "rejected")
        self.assertEqual(result["schema_version"], 1)
        self.assertIn("alternate camera/time/render controls changed", result["reason"])
        self.assertEqual(result["views"], {})
        self.assertFalse(any(self.out.iterdir()))

    def test_randomized_candidate_can_only_get_advisory_statistics(self):
        _fixture(self.candidate, candidate=True)
        result = inspect_finish_pair(self.control, self.candidate, self.out)
        self.assertEqual(result["status"], "measured")
        self.assertEqual(result["schema_version"], 1)
        self.assertEqual(result["visual_verdict"], "unjudged")
        self.assertIn("No brush direction", result["scope"])
        self.assertEqual(result["bindings"]["scene_sha256"], digest(self.control/"scene.json"))
        self.assertEqual(result["bindings"]["control_receipt_sha256"], digest(self.control/"receipt.json"))
        self.assertEqual(result["bindings"]["candidate_receipt_sha256"], digest(self.candidate/"receipt.json"))
        for view, stats in result["views"].items():
            self.assertGreater(stats["upright"]["mean_abs_rgb8_code_delta"], 50)
            self.assertGreater(stats["protected_base"]["mean_abs_rgb8_code_delta"], 50)
            hashed = result["bindings"]["views"][view]
            self.assertEqual(hashed["candidate_png_sha256"], digest(self.candidate/f"{view}.png"))
        for file in result["artifacts"].values():
            self.assertTrue((self.out/file).is_file())
        data = json.loads((self.out/result["artifacts"]["report"]).read_text())
        self.assertEqual(data["bindings"], result["bindings"])

    def test_modified_capture_bytes_cannot_inherit_prior_receipt(self):
        _fixture(self.candidate, candidate=True)
        (self.candidate / "hero.png").write_bytes(b"bad PNG")
        result = inspect_finish_pair(self.control, self.candidate, self.out)
        self.assertEqual(result["status"], "rejected")
        self.assertIn("hash mismatch: hero.png", result["reason"])
        self.assertFalse(any(self.out.iterdir()))


if __name__ == "__main__":
    unittest.main()
