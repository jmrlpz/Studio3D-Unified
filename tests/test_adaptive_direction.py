import copy
import unittest

from studio3d.adaptive_craft import build, measure_contact
from studio3d.adaptive_direction import propose


PLAN = {"route": {"kind": "bench_stand"}}


class TestAdaptiveDirection(unittest.TestCase):
    def setUp(self):
        built = build(PLAN)
        self.assertEqual(built["status"], "built")
        self.scene = built["scene"]
        self.observations = built["observations"]

    def test_correction_uses_full_footprint_and_does_not_apply(self):
        before = copy.deepcopy((self.scene, self.observations))
        outcome = propose(PLAN, self.scene, self.observations)
        self.assertEqual(outcome["status"], "proposed")
        self.assertEqual(outcome["proposal"], {
            "operation": "translate", "asset_id": "upright", "delta_m": [0, 0, -.003]})
        self.assertEqual(outcome["measurement"]["coverage"], "complete")
        self.assertEqual((self.scene, self.observations), before)

    def test_uses_measured_gap_not_stand_name_or_default(self):
        self.set_z(.063)
        outcome = propose(PLAN, self.scene, [measure_contact(self.scene)])
        self.assertEqual(outcome["proposal"]["delta_m"], [0, 0, -.002])

    def test_missing_stale_forged_and_duplicate_witnesses_block(self):
        self.assertBlocked([])
        observed = next(x for x in self.observations if x["kind"] == "contact")
        self.assertBlocked([observed, observed])
        self.assertBlocked([{**observed, "min_gap_m": .002, "max_gap_m": .002}])
        self.set_z(.063)
        self.assertBlocked([observed])

    def test_unsupported_or_unsafe_source_blocks(self):
        cases = [
            ("partial footprint", "center_m", [.059, 0, .064]),
            ("not parallel", "rotation_deg", [0, 1, 0]),
            ("material penetration", "center_m", [0, 0, .059]),
            ("out of range", "center_m", [0, 0, .068]),
        ]
        for name, field, value in cases:
            with self.subTest(name=name):
                scene = copy.deepcopy(self.scene)
                next(o for o in scene["objects"] if o["id"] == "upright")[field] = value
                self.assertEqual(propose(PLAN, scene, [measure_contact(scene)])["status"], "blocked")
        self.scene["protect"].append("upright")
        self.assertBlocked([measure_contact(self.scene)])

    def test_contact_pass_or_native_route_means_no_proposal(self):
        self.set_z(.061)
        self.assertEqual(propose(PLAN, self.scene, [measure_contact(self.scene)])["status"], "none")
        self.assertEqual(propose({"route": {"kind": "native"}}, {}, [])["status"], "none")

    def set_z(self, z):
        next(o for o in self.scene["objects"] if o["id"] == "upright")["center_m"][2] = z

    def assertBlocked(self, observations):
        outcome = propose(PLAN, self.scene, observations)
        self.assertEqual(outcome["status"], "blocked")
        self.assertIsNone(outcome["proposal"])


class TestAppliedDirection(unittest.TestCase):
    def setUp(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory

        self.temporary = TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.out = self.root / "candidate"
        self.out.mkdir()
        self.source = self.root / "bench-source.json"
        self.scene = build(PLAN)["scene"]

    def test_scoped_sibling_reopens_and_baseline_is_byte_identical(self):
        from studio3d.base import digest, read
        from studio3d.workshop import prepare

        result, original = self.run_edit()
        self.assertEqual(result["status"], "candidate", result)
        paths = {key: self.out / value for key, value in result["artifacts"].items()}
        self.assertEqual(paths["scene"].name, "scene.json")
        receipt = read(paths["receipt"])
        self.assertEqual(receipt["source_sha256"], digest(self.source))
        self.assertEqual(receipt["candidate_sha256"], digest(paths["scene"]))
        self.assertEqual(receipt["accepted_state"], "unchanged")
        self.assertEqual(receipt["artistic_review"], "pending")
        self.assertFalse(receipt["matched_imagery_verified"])
        self.assertTrue(receipt["source_reopened"])
        self.assertEqual(read(paths["edit"])["base_sha256"], digest(self.source))
        reopened = prepare(paths["scene"])
        self.assertLessEqual(measure_contact(reopened)["abs_residual_m"], .0002)
        next(row for row in self.scene["objects"] if row["id"] == "upright")["center_m"][2] -= .003
        self.assertEqual(self.scene, reopened)
        self.assertEqual(self.source.read_bytes(), original)

    def test_transfer_reuses_real_measurement_on_a_different_size_and_gap(self):
        from studio3d.base import read

        self.source = self.root / "cabinetry-flat-joint.json"
        base = next(row for row in self.scene["objects"] if row["id"] == "base")
        upright = next(row for row in self.scene["objects"] if row["id"] == "upright")
        base["size_m"] = [.15, .08, .020]
        base["center_m"][2] = .010
        upright["size_m"] = [.026, .016, .070]
        upright["center_m"][2] = .0575  # 20 mm top + 2.5 mm gap + 35 mm half-height
        result, original = self.run_edit()
        self.assertEqual(result["status"], "candidate", result)
        receipt = read(self.out / result["artifacts"]["receipt"])
        self.assertEqual(receipt["edit"]["delta_m"], [0, 0, -.0025])
        self.assertAlmostEqual(receipt["before"]["abs_residual_m"], .0025)
        self.assertAlmostEqual(receipt["after"]["abs_residual_m"], 0.)
        self.assertEqual(self.source.read_bytes(), original)

    def test_rejects_smuggled_protected_changes_before_any_image_score(self):
        from unittest.mock import patch
        from studio3d import workshop
        from studio3d.base import read

        original_prepare = workshop.prepare
        for kind, expected_path in (("base", "objects[1].roughness"), ("lens", "lens_mm"),
                                    ("camera", "eye_m[0]"), ("light", "key_m[1]")):
            with self.subTest(kind=kind):
                self.out = self.root / kind
                self.out.mkdir()

                def accidental_overreach(source, edit=None):
                    scene = original_prepare(source, edit)
                    if edit is not None:
                        if kind == "base":
                            scene["objects"][1]["roughness"] = .6
                        elif kind == "lens":
                            scene["lens_mm"] += 1
                        elif kind == "camera":
                            scene["eye_m"][0] += .01
                        else:
                            scene["key_m"][1] += .007
                    return scene

                with patch.object(workshop, "prepare", accidental_overreach):
                    result, original = self.run_edit()
                self.assertEqual(result["status"], "rejected")
                self.assertNotIn("scene", result["artifacts"])
                self.assertFalse((self.out / "scene.json").exists())
                receipt = read(self.out / result["artifacts"]["receipt"])
                self.assertIn(expected_path, receipt["unexpected_source_paths"])
                self.assertEqual(receipt["decision"]["disposition"], "rejected")
                self.assertTrue(receipt["decision"]["revision"].startswith("rejected-"))
                self.assertEqual(receipt["accepted_state"], "unchanged")
                self.assertFalse(receipt["matched_imagery_verified"])
                self.assertGreater(receipt["before"]["abs_residual_m"], .0029)
                self.assertTrue(receipt["after"]["contact_pass"])
                self.assertEqual(self.source.read_bytes(), original)
                self.assertAlmostEqual(measure_contact(original_prepare(self.source))["abs_residual_m"], .003)

    def test_refuses_existing_output_or_stale_measurement(self):
        from studio3d.adaptive_direction import apply_proposal

        witness = measure_contact(self.scene)
        self.scene["objects"][2]["center_m"][2] = .063
        result, original = self.run_edit([witness])
        self.assertEqual(result["status"], "rejected")
        self.assertNotIn("scene", result["artifacts"])
        receipt_before = (self.out / "receipt.json").read_bytes()
        result = apply_proposal(self.source, PLAN, [measure_contact(self.scene)], self.out)
        self.assertEqual(result["status"], "rejected")
        self.assertEqual((self.out / "receipt.json").read_bytes(), receipt_before)
        self.assertEqual(self.source.read_bytes(), original)

    def run_edit(self, observations=None):
        from studio3d.adaptive_direction import apply_proposal
        from studio3d.base import write

        write(self.source, self.scene)
        start = self.source.read_bytes()
        obs = [measure_contact(self.scene)] if observations is None else observations
        return apply_proposal(self.source, PLAN, obs, self.out), start
