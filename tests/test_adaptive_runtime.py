"""Runtime adapter contract (a missing browser is not reported as a render)."""
import base64
import io
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image, ImageDraw

from studio3d import adaptive_runtime as runtime


def box(name, center, size, bevel=0.0, shape="box"):
    return dict(id=name, shape=shape, center_m=center, size_m=size, rotation_deg=[0, 0, 0],
                bevel_m=bevel, color=[0.5, 0.28, 0.1], roughness=0.3, metallic=0.2, glow=0)


def fixture():
    return dict(
        schema_version=1, units="m", eye_m=[0.225, -0.340, 0.185], look_m=[0, 0, 0.037],
        alternate_m=[-0.240, -0.290, 0.145], key_m=[-0.155, -0.175, 0.260], lens_mm=48,
        sky=[0.17, 0.20, 0.23], selected_1080=False,
        objects=[box("base", [0, 0, 0.008], [0.120, 0.070, 0.016], bevel=0.0009),
                 box("upright", [0, 0, 0.064], [0.018, 0.014, 0.090])],
        protect=["base"], contacts=[dict(above="upright", below="base", tolerance_m=0.0002)],
    )


def sample_png(blank):
    data = io.BytesIO()
    image = Image.new("RGB", (256, 192), "#16294f")
    if not blank:
        draw = ImageDraw.Draw(image)
        for i, color in enumerate(("white", "orange", "black", "turquoise")):
            draw.rectangle((i * 10, 0, (i + 1) * 10, 10), fill=color)
    image.save(data, format="PNG")
    return "data:image/png;base64," + base64.b64encode(data.getvalue()).decode()


class RuntimeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.scene = self.root / "input.json"
        self.out = self.root / "preview"
        self.out.mkdir()
        self.scene.write_text(json.dumps(fixture()), encoding="utf-8")

    def test_preview_never_infers_renderer(self):
        before = self.scene.read_bytes()
        result = runtime.preview(self.scene, self.out)
        self.assertEqual(result["requested_engine"], "auto")
        self.assertEqual(self.scene.read_bytes(), before)
        receipt = json.loads((self.out / result["artifacts"]["receipt"]).read_text())
        if result["status"] == "rendered":
            self.assertEqual(result["observed_backend"], "three-webgl2")
            self.assertGreaterEqual(min(receipt["browser"]["readback"].values()), 4)
            for view in ("hero", "alternate"):
                with Image.open(self.out / result["artifacts"][view]) as image:
                    self.assertEqual(image.size, (256, 192))
        else:
            self.assertEqual(result["status"], "diagnostic")
            self.assertIsNone(result["observed_backend"])
            self.assertIsNone(receipt["browser"])
            self.assertNotIn("hero", result["artifacts"])
            with Image.open(self.out / result["artifacts"]["schematic"]) as image:
                self.assertEqual(image.size, (512, 256))
        if receipt["graph"]:
            graph = receipt["graph"]
            self.assertEqual(graph["bounds_frame"], "right-handed-Y-up-metres")
            rows = {o["id"]: o for o in graph["objects"]}
            gap = rows["upright"]["bounds_m"][0][1] - rows["base"]["bounds_m"][1][1]
            self.assertAlmostEqual(gap, 0.003, delta=1e-8)
            self.assertNotEqual(graph["view_matrices"]["hero"]["world"], graph["view_matrices"]["alternate"]["world"])

    def test_three_graph_when_pinned_dependency_available(self):
        node = shutil.which("node")
        if not node or not (runtime.ROOT / "node_modules" / "three" / "package.json").is_file():
            self.skipTest("Pinned Node + Three dependencies unavailable")
        run = subprocess.run(
            [node, "--input-type=module", "-e",
             "import {readFileSync} from 'node:fs'; import {inspect} from './web/adaptive-scene.mjs';"
             "console.log(JSON.stringify(inspect(JSON.parse(readFileSync(0,'utf8')))));"],
            cwd=runtime.ROOT, input=json.dumps(fixture()), text=True, capture_output=True,
            timeout=8, check=True,
        )
        proof = json.loads(run.stdout)
        self.assertEqual(proof["three_revision"], "187")
        self.assertEqual(proof["view_matrices"]["hero"]["world"][12:15], [0.225, 0.185, 0.340])
        self.assertGreater(proof["objects"][0]["vertex_count"], proof["objects"][1]["vertex_count"])

    def test_explicit_blender_no_substitution(self):
        with patch.object(runtime, "_probe", side_effect=AssertionError("Three must not run")):
            result = runtime.preview(self.scene, self.out, engine="blender")
        self.assertEqual((result["requested_engine"], result["status"]), ("blender", "unavailable"))
        self.assertEqual(list(self.out.iterdir()), [])

    def test_unsupported_shape_and_existing_output(self):
        doc = fixture()
        doc["objects"][1]["shape"] = "ring"
        self.scene.write_text(json.dumps(doc), encoding="utf-8")
        result = runtime.preview(self.scene, self.out, engine="three")
        self.assertEqual(result["status"], "unavailable")
        self.assertIn("ring", result["reason"])
        mark = self.out / "hero.png"
        mark.write_bytes(b"keep")
        with self.assertRaises(ValueError):
            runtime.preview(self.scene, self.out)
        self.assertEqual(mark.read_bytes(), b"keep")

    def test_png_gate_rejects_blank_even_if_subprocess_alleges_readback(self):
        good = dict(png=sample_png(False), sampled_colors_lower_bound=5)
        blank = dict(png=sample_png(True), sampled_colors_lower_bound=5)
        self.assertEqual(set(runtime._frames({"frames": {"hero": good, "alternate": good}})),
                         {"hero", "alternate"})
        with self.assertRaises(ValueError):
            runtime._frames({"frames": {"hero": good, "alternate": blank}})
