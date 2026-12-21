"""Local glTF validator and real Three GLB graph transfer, no browser required."""
import hashlib
import json
import os
import shutil
import struct
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from studio3d.adaptive_runtime import ROOT, compare_glb_pixels, compare_glb_replacement


def synthetic_glb(path, *, upright=0.019, base=0.0, lens=0.548, reorder=False, external=False):
    # One tiny indexed-independent triangle reused for three test instances.
    data = struct.pack("<9f", 0, 0, 0, .01, 0, 0, 0, .01, 0)
    data += struct.pack("<9f", 0, 0, 1, 0, 0, 1, 0, 0, 1)
    data += struct.pack("<6f", 0, 0, 1, 0, 0, 1)
    doc = {
        "asset": {"version": "2.0"},
        "extensionsUsed": ["KHR_lights_punctual"],
        "extensions": {"KHR_lights_punctual": {"lights": [{"type": "point", "intensity": 2}]}},
        "scene": 0,
        "scenes": [{"nodes": [1, 0, 2, 3, 4] if reorder else [0, 1, 2, 3, 4],
                    "extras": {"controls": "locked"}}],
        "nodes": [{"name": "stage", "mesh": 0},
                  {"name": "base", "mesh": 1, "translation": [base, 0, 0]},
                  {"name": "upright", "mesh": 2, "translation": [0, upright, 0]},
                  {"name": "key", "extensions": {"KHR_lights_punctual": {"light": 0}}},
                  {"name": "camera", "camera": 0, "translation": [0, .1, 1]}],
        "cameras": [{"type": "perspective",
                     "perspective": {"aspectRatio": 1.333333333, "zfar": 100, "znear": .001, "yfov": lens}}],
        "materials": [{"pbrMetallicRoughness": {"baseColorFactor": [i, .2, .3, 1]}} for i in (.1, .2, .3)],
        "meshes": [{"primitives": [{"attributes": {"POSITION":0, "NORMAL":1, "TEXCOORD_0":2},
                                    "material": i}]} for i in range(3)],
        "accessors": [{"bufferView": i, "componentType": 5126, "count": 3, "type": kind}
                      for i, kind in enumerate(("VEC3", "VEC3", "VEC2"))],
        "bufferViews": [{"buffer": 0, "byteOffset": offset, "byteLength": length,
                         "target":34962} for offset, length in ((0,36), (36,36), (72,24))],
        "buffers": [{"byteLength": len(data)}],
    }
    doc["accessors"][0].update(min=[0,0,0], max=[.01,.01,0])
    if external:
        doc["buffers"][0]["uri"] = "https://not-used.invalid/data.bin"
    header = json.dumps(doc).encode()
    header += b" " * (-len(header) % 4)
    path.write_bytes(struct.pack("<5I",0x46546c67,2,28+len(header)+len(data),len(header),0x4e4f534a)
                     + header + struct.pack("<2I",len(data),0x004e4942) + data)


class GlbSwapTests(unittest.TestCase):
    def setUp(self):
        if not shutil.which("node") or not all(
            (ROOT / "node_modules" / module / "package.json").exists()
            for module in ("three","gltf-validator")
        ):
            self.skipTest("Pinned Three.js / glTF validator unavailable")
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve()
        self.base, self.candidate = self.root / "baseline.glb", self.root / "candidate.glb"
        synthetic_glb(self.base)

    def compare(self, **changes):
        tmp = Path(tempfile.mkdtemp(dir=self.root))
        synthetic_glb(self.candidate, **changes)
        before = [hashlib.sha256(p.read_bytes()).hexdigest() for p in (self.base,self.candidate)]
        result = compare_glb_replacement(self.base,self.candidate,tmp)
        after = [hashlib.sha256(p.read_bytes()).hexdigest() for p in (self.base,self.candidate)]
        self.assertEqual(before,after)
        self.assertTrue((tmp / result["artifacts"]["receipt"]).is_file())
        return result

    def test_swapped_upright_matches_fresh_load(self):
        result = self.compare(upright=.016)
        self.assertEqual(result["status"],"equivalent",result)
        self.assertTrue(result["protected_unchanged"])
        self.assertEqual(result["patched_sha256"],result["fresh_sha256"])
        self.assertAlmostEqual(result["target_translation_delta_m"][1],-.003,places=10)
        self.assertEqual(result["candidate"]["errors"],0)

    def test_protected_transforms_lens_and_order_are_rejected(self):
        for changes in ({"base":.001}, {"lens":.7}, {"reorder":True}):
            with self.subTest(changes=changes):
                result = self.compare(upright=.016,**changes)
                self.assertEqual(result["status"],"different",result)
                self.assertFalse(result["protected_unchanged"])

    def test_no_change_or_external_resources_do_not_pass(self):
        unchanged = self.compare()
        self.assertEqual(unchanged["status"],"different",unchanged)
        self.assertFalse(unchanged["target_changed"])
        external = self.compare(external=True)
        self.assertEqual(external["status"],"unavailable",external)


    def test_pixel_path_rejects_graph_mismatch_and_retains_graph_if_browser_unavailable(self):
        # A wrong camera must not get a browser result, even with a valid Chromium installed.
        mismatch = Path(tempfile.mkdtemp(dir=self.root))
        synthetic_glb(self.candidate, upright=.016, lens=.7)
        result = compare_glb_pixels(self.base, self.candidate, mismatch)
        self.assertEqual(result["status"], "different")
        self.assertIsNone(result["observed_backend"])
        self.assertEqual(set(result["artifacts"]), {"graph", "receipt"})
        no_browser = Path(tempfile.mkdtemp(dir=self.root))
        synthetic_glb(self.candidate, upright=.016)
        with patch.dict(os.environ, {"STUDIO3D_CHROME": str(self.root / "nonexistent")}):
            result = compare_glb_pixels(self.base, self.candidate, no_browser)
        self.assertEqual(result["status"], "unavailable")
        self.assertIsNone(result["observed_backend"])
        graph = json.loads((no_browser / result["artifacts"]["graph"]).read_text())
        self.assertEqual(graph["status"], "equivalent")
        self.assertEqual(set(result["artifacts"]), {"graph", "receipt"})

    def test_actual_matched_browser_pair_when_provisioned(self):
        a, b = os.getenv("STUDIO3D_TEST_BASE_GLB"), os.getenv("STUDIO3D_TEST_CANDIDATE_GLB")
        if not (a and b and os.getenv("STUDIO3D_CHROME")):
            self.skipTest("requires explicit local Chromium and validated native fixture paths")
        out = Path(tempfile.mkdtemp(dir=self.root))
        a, b = Path(a), Path(b)
        source_before = [hashlib.sha256(p.read_bytes()).digest() for p in (a,b)]
        result = compare_glb_pixels(a,b,out)
        self.assertEqual(result["status"], "equivalent",result)
        self.assertEqual(result["observed_backend"], "three-webgl2")
        self.assertTrue(result["browser"]["protected_controls_unchanged"])
        self.assertGreater(result["browser"]["baseline_to_swapped"]["pixels"], 0)
        self.assertEqual(result["browser"]["swapped_to_fresh"]["pixels"], 0)
        self.assertEqual(result["browser"]["transport"], "served localhost (fixed routes)")
        self.assertEqual(source_before,[hashlib.sha256(p.read_bytes()).digest() for p in (a,b)])
