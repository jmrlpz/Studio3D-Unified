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
