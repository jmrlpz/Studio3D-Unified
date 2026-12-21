"""Minimum assembly lab acceptance without launching a renderer."""
from copy import deepcopy
from importlib.util import find_spec
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from studio3d.base import ROOT

DEV_BRIEF = (
    "Create an editable 180 mm porcelain seed-sorting tray with five offset kidney-shaped "
    "recesses, a continuous rim, a flat non-rocking foot, and a separate removable celadon "
    "scoop that nests flush without intersections. Light it with a cloudy window; preserve "
    "the eye-level hero and overhead alternate through material changes."
)
OTHER_BRIEF = (
    "Model a curved stained-glass overdoor with a brass hinge and crackled amber panes. "
    "Make it editable, keeping the original wall opening and observer position."
)
PROTECTED = ["stage", "camera_hero", "camera_alternate", "window"]


def dev_spec():
    """Published development geometry, deliberately not a transfer case."""
    layout = (
        (-.055, .023, .038, .030), (-.005, .026, .038, .030),
        (.048, .022, .038, .030), (-.052, -.025, .046, .032),
        (.025, -.025, .066, .032),
    )
    return {
        "schema_version": 1, "kind": "recessed_plate", "units": "m",
        "body": {"id": "tray", "length_m": .18, "width_m": .112,
                 "height_m": .018, "corner_m": .012},
        "wells": [{"id": f"well_{n}", "center_m": [x, y], "size_m": [w, d],
                   "depth_m": .007, "indent": .17} for n, (x, y, w, d) in enumerate(layout, 1)],
        "insert": {"id": "scoop", "well_id": "well_5", "clearance_m": .0012, "seated_top_m": .018},
        "cameras": {"hero_m": [.20, -.25, .089], "alternate_m": [0, 0, .30],
                    "aim_m": [0, 0, .015], "lens_mm": 55},
        "protection": PROTECTED.copy(),
        "provenance": {"brief": "reconstructed published exercise", "length_m": "brief",
                       "other_dimensions": "assumed", "cameras": "locked development poses"},
    }


def cli(*args):
    return subprocess.run([sys.executable, "-B", "-m", "studio3d", *map(str, args)],
                          cwd=ROOT, capture_output=True, text=True, timeout=15)


class OldWorkflowCompatibility(unittest.TestCase):
    def test_legacy_adaptive_dry_run_never_routes_to_assembly(self):
        # Assembly is isolated. Do not send the adaptive prefix to a second renderer.
        with tempfile.TemporaryDirectory(prefix="assembly-old-cli-") as tmp:
            base = Path(tmp).resolve()
            brief, out = base/"brief.txt", base/"new-output"
            brief.write_text(DEV_BRIEF, encoding="utf-8")
            original = brief.read_bytes()
            process = cli("adaptive", "--brief", brief, "--out", out, "--engine", "blender", "--dry-run", "--json")
            self.assertEqual(process.returncode, 0, (process.stdout, process.stderr))
            response = json.loads(process.stdout)
            self.assertTrue(response["dry_run"])
            self.assertEqual(response["writes"], 0)
            self.assertEqual(response["plan"]["route"]["kind"], "native")
            self.assertEqual(response["plan"]["route"]["requested_engine"], "blender")
            self.assertFalse(out.exists())
            self.assertEqual(brief.read_bytes(), original)


class AssemblyPlanCompatibility(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if find_spec("studio3d.assembly_plan") is None:
            if os.environ.get("STUDIO3D_REQUIRE_ASSEMBLY_PLAN") == "1":
                raise AssertionError("Required assembly planner has not been integrated")
            raise unittest.SkipTest("Assembly planner is not present in this worktree")

    def test_development_brief_and_unrelated_native_handoff(self):
        from studio3d.assembly_plan import plan, validate_spec

        result = plan(DEV_BRIEF)
        self.assertEqual(result["status"], "supported")
        self.assertTrue(result["reason"])
        spec = validate_spec(result["spec"])
        self.assertEqual(spec["units"], "m")
        self.assertEqual(spec["body"]["length_m"], .18)
        self.assertEqual(len(spec["wells"]), 5)
        self.assertIn(spec["insert"]["well_id"], {well["id"] for well in spec["wells"]})
        self.assertGreater(spec["insert"]["clearance_m"], 0)
        self.assertEqual(set(spec["protection"]), set(PROTECTED))
        self.assertNotEqual(spec["cameras"]["hero_m"], spec["cameras"]["alternate_m"])
        self.assertTrue(spec["provenance"])
        handed_off = plan(OTHER_BRIEF)
        self.assertEqual(handed_off["status"], "native")
        self.assertIsNone(handed_off["spec"])
        self.assertTrue(handed_off["reason"])

    def test_valid_metric_spec_keeps_protected_observer_and_inputs(self):
        from studio3d.assembly_plan import validate_spec

        given = dev_spec()
        original = deepcopy(given)
        normalized = validate_spec(given)
        self.assertEqual(given, original, "validation mutated the submitted source")
        self.assertEqual(normalized["protection"], PROTECTED)
        self.assertEqual(normalized["cameras"], original["cameras"])
        self.assertFalse(any(row["center_m"] == normalized["wells"][4]["center_m"]
                             for row in normalized["wells"][:4]))

    def test_invalid_interference_and_nonauthoritative_data_rejected(self):
        from studio3d.assembly_plan import validate_spec

        cases = []
        for name in ("overlapping wells", "wrong units", "nonfinite length",
                     "duplicate body/well identity", "missing nest", "untrusted adapter path"):
            sample = dev_spec()
            if name == "overlapping wells":
                sample["wells"][1]["center_m"] = sample["wells"][0]["center_m"].copy()
            elif name == "wrong units":
                sample["units"] = "mm"
            elif name == "nonfinite length":
                sample["body"]["length_m"] = float("nan")
            elif name == "duplicate body/well identity":
                sample["wells"][0]["id"] = sample["body"]["id"]
            elif name == "missing nest":
                sample["insert"]["well_id"] = "no_such_well"
            else:
                sample["adapter"] = "outside.py"
            cases.append((name, sample))
        for name, sample in cases:
            with self.subTest(name=name):
                with self.assertRaises(ValueError):
                    validate_spec(sample)
