"""Minimum assembly lab acceptance without launching a renderer."""
from copy import deepcopy
from importlib.util import find_spec
import hashlib
import json
import os
import re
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


def cli(*args, env=None):
    return subprocess.run([sys.executable, "-B", "-m", "studio3d", *map(str, args)],
                          cwd=ROOT, capture_output=True, text=True, timeout=15, env=env)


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


def read_finite_json(text):
    def not_finite(token):
        raise AssertionError(f"Unexpected non-finite JSON token {token}")
    return json.loads(text, parse_constant=not_finite)


class AssemblyPublicCompatibility(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        process = cli("--help")
        if process.returncode != 0:
            raise AssertionError(process.stderr)
        if re.search(r"^\s+assembly\s", process.stdout, flags=re.MULTILINE) is None:
            if os.environ.get("STUDIO3D_REQUIRE_ASSEMBLY_CLI") == "1":
                raise AssertionError("Required assembly CLI has not been integrated")
            raise unittest.SkipTest("Optional assembly CLI is not registered in this worktree")

    def fixture(self):
        temp = tempfile.TemporaryDirectory(prefix="assembly-public-cli-")
        self.addCleanup(temp.cleanup)
        return Path(temp.name).resolve()

    def invoke(self, flag, source, out, *extra, env=None):
        return cli("assembly", flag, source, "--out", out, *extra, "--json", env=env)

    def assert_no_write_dry_run(self, flag, source, out):
        original = source.read_bytes()
        result = self.invoke(flag, source, out, "--dry-run")
        self.assertEqual(result.returncode, 0, (result.stdout, result.stderr))
        receipt = read_finite_json(result.stdout)
        self.assertTrue(receipt["dry_run"])
        self.assertEqual(receipt["writes"], 0)
        self.assertEqual(receipt["status"], "planned")
        self.assertEqual(receipt["schema_version"], 1)
        self.assertEqual(receipt["input"]["kind"], flag.removeprefix("--"))
        self.assertEqual(receipt["input"]["sha256"], hashlib.sha256(original).hexdigest())
        self.assertEqual(receipt["plan"]["spec"]["body"]["length_m"], .18)
        self.assertEqual(receipt["accepted_state"], "unchanged")
        self.assertFalse(out.exists())
        self.assertEqual(source.read_bytes(), original)
        return receipt

    def test_real_public_brief_and_spec_dry_runs_are_finite_and_write_nothing(self):
        root = self.fixture()
        brief, spec = root/"brief.txt", root/"assembly.json"
        brief.write_text(DEV_BRIEF, encoding="utf-8")
        spec.write_text(json.dumps(dev_spec()), encoding="utf-8")
        for flag, source in (("--brief", brief), ("--spec", spec)):
            with self.subTest(flag=flag):
                self.assert_no_write_dry_run(flag, source, root/"fresh-dry-run")

    def test_bad_spec_and_existing_output_do_not_overwrite(self):
        root = self.fixture()
        illegal, good = root/"bad.json", root/"good.json"
        spec = dev_spec()
        spec["wells"][1]["center_m"] = spec["wells"][0]["center_m"]
        illegal.write_text(json.dumps(spec), encoding="utf-8")
        good.write_text(json.dumps(dev_spec()), encoding="utf-8")
        missing = root/"may-not-exist"
        failed = self.invoke("--spec", illegal, missing, "--dry-run")
        self.assertNotEqual(failed.returncode, 0)
        self.assertFalse(missing.exists())
        prior = root/"earlier-candidate"
        prior.mkdir()
        marker = prior/"keep"
        marker.write_text("previous accepted source", encoding="utf-8")
        rejected = self.invoke("--spec", good, prior, env=self.lock_scope(root))
        self.assertEqual(rejected.returncode, 2, (rejected.stdout, rejected.stderr))
        self.assertEqual(list(prior.iterdir()), [marker])
        self.assertEqual(marker.read_text(encoding="utf-8"), "previous accepted source")

    def lock_scope(self, root):
        # These tests never render; isolate their bookkeeping lock from the
        # concurrent native evaluation window.
        run_tmp = root/"tmp"
        run_tmp.mkdir(exist_ok=True)
        return dict(os.environ, TMPDIR=str(run_tmp), TEMP=str(run_tmp), TMP=str(run_tmp))

    def test_unsupported_brief_returns_native_planning_only(self):
        root = self.fixture()
        source, out = root/"unrelated.txt", root/"unsupported"
        source.write_text(OTHER_BRIEF, encoding="utf-8")
        run = self.invoke("--brief", source, out, env=self.lock_scope(root))
        self.assertEqual(run.returncode, 0, (run.stdout, run.stderr))
        manifest = read_finite_json((out/"manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(read_finite_json(run.stdout), manifest)
        self.assertEqual(manifest["status"], "planning_only")
        self.assertEqual(manifest["plan"]["status"], "native")
        self.assertIsNone(manifest["plan"]["spec"])
        self.assertNotIn("native", manifest)
        self.assertFalse((out/"assembly-spec.json").exists())
        self.assertEqual(manifest["accepted_state"], "unchanged")

    def test_missing_blender_archives_partial_without_claiming_reopen(self):
        root = self.fixture()
        source, out = root/"valid.json", root/"partial"
        source.write_text(json.dumps(dev_spec()), encoding="utf-8")
        original = source.read_bytes()
        no_blender = root/"nonexistent-Blender"
        self.assertFalse(no_blender.exists())
        env = self.lock_scope(root) | {"STUDIO3D_BLENDER": str(no_blender)}
        run = self.invoke("--spec", source, out, env=env)
        self.assertEqual(run.returncode, 0, (run.stdout, run.stderr))
        manifest = read_finite_json((out/"manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(read_finite_json(run.stdout), manifest)
        self.assertEqual(manifest["schema_version"], 1)
        self.assertEqual(manifest["status"], "partial")
        self.assertEqual(manifest["visual_review"], "pending")
        self.assertEqual(manifest["accepted_state"], "unchanged")
        self.assertEqual(manifest["input"]["sha256"], hashlib.sha256(original).hexdigest())
        self.assertEqual(source.read_bytes(), original)
        self.assertEqual(manifest["native"]["artifact_root"], "native")
        self.assertEqual(manifest["native"]["status"], "unavailable")
        self.assertIsNone(manifest["native"]["observed_backend"])
        self.assertNotIn("verification", manifest)
        self.assertNotIn("source", manifest["native"]["artifacts"])
        self.assertNotIn("hero", manifest["native"]["artifacts"])
        self.assertTrue((out/"assembly-spec.json").is_file())

    def test_opt_in_archive_has_verified_finite_source_and_capture_refs(self):
        archive = os.environ.get("STUDIO3D_ASSEMBLY_ARCHIVE")
        if not archive:
            self.skipTest("Set STUDIO3D_ASSEMBLY_ARCHIVE to a verified existing public output; never rerenders")
        root = Path(archive).resolve(strict=True)
        manifest_file = root/"manifest.json"
        original_digest = hashlib.sha256(manifest_file.read_bytes()).hexdigest()
        manifest = read_finite_json(manifest_file.read_text(encoding="utf-8"))
        self.assertEqual(manifest["status"], "geometry_verified")
        self.assertEqual(manifest["visual_review"], "pending")
        self.assertEqual(manifest["accepted_state"], "unchanged")
        self.assertEqual(manifest["verification"]["status"], "pass")
        stage = manifest["native"]
        self.assertEqual(stage["artifact_root"], "native")
        self.assertEqual(stage["status"], "rendered")
        self.assertEqual(stage["observed_backend"], "blender-cycles-cpu")
        files = {}
        for role, name in stage["artifacts"].items():
            self.assertTrue(name and "/" not in name and "\\" not in name and ":" not in name)
            target = root/"native"/name
            self.assertFalse(target.is_symlink())
            self.assertTrue(target.resolve(strict=True).is_relative_to(root/"native"))
            self.assertTrue(target.is_file() and target.stat().st_size > 0, role)
            files[role] = target
        self.assertTrue({"source", "measurements", "receipt", "hero", "alternate"} <= files.keys())
        native = read_finite_json(files["receipt"].read_text(encoding="utf-8"))
        self.assertTrue(native["source_reopened"])
        from PIL import Image, ImageStat
        for role in ("hero", "alternate"):
            with Image.open(files[role], formats=["PNG"]) as image:
                self.assertEqual(image.size, (256, 192))
                self.assertGreater(max(ImageStat.Stat(image.convert("RGB")).stddev), 2.0)
        self.assertEqual(set(native["hashes"]), set(files)-{"receipt"})
        for role, expected in native["hashes"].items():
            self.assertEqual(hashlib.sha256(files[role].read_bytes()).hexdigest(), expected, role)
        self.assertEqual(native["input_sha256"], hashlib.sha256((root/"assembly-spec.json").read_bytes()).hexdigest())
        self.assertEqual(hashlib.sha256(manifest_file.read_bytes()).hexdigest(), original_digest)
