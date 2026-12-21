"""Preregistered trajectory only; no claim of collision/free space."""
import copy
import hashlib
import json
import math
import unittest

from studio3d.assembly_access import plan_access
from studio3d.assembly_plan import plan, validate_insert_feature

BRIEF = (
    "Create an editable 180 mm porcelain seed-sorting tray with five offset kidney-shaped recesses, "
    "a continuous rim, a flat non-rocking foot, and a separate removable celadon scoop that nests flush "
    "without intersections. Light it with a cloudy window; preserve the eye-level hero and overhead "
    "alternate through material changes."
)


class ScoopAccessPlanTests(unittest.TestCase):
    def test_independent_locked_geometry_and_phase_positions(self):
        spec = plan(BRIEF)["spec"]
        output = plan_access(spec)
        self.assertEqual(output["policy_id"], "scoop_access_jaws_v1")
        self.assertEqual((output["major_axis"],output["pinch_axis"]), ("x","y"))
        self.assertEqual(output["pad"]["size_m"], [.006,.009,.0016])
        self.assertEqual(output["pad"]["xy_corner_radius_m"], .00065)
        self.assertEqual(output["policy"]["minimum_clearance_m"], .000125)
        self.assertEqual(output["policy"]["final_hover_m"], .0002)
        self.assertEqual(output["policy"]["max_step_m"], .00025)
        samples = output["samples"]
        self.assertEqual([s["index"] for s in samples], list(range(25)))
        self.assertEqual([s["phase"] for s in samples], ["descent"]*21+["closing"]*4)
        self.assertEqual(output["retreat_sample_indices"], list(reversed(range(25))))
        for sample, expected in (
            (samples[0], ((.03688,-.0327,.01905),(.03688,-.0173,.01905))),
            (samples[20], ((.03688,-.0327,.01412),(.03688,-.0173,.01412))),
            (samples[-1], ((.03688,-.0317,.01412),(.03688,-.0183,.01412))),
        ):
            for label,target in zip(("left_center_m","right_center_m"), expected, strict=True):
                self.assertLess(math.dist(sample[label],target),1e-9)
        for a,b in zip(samples,samples[1:]):
            self.assertLessEqual(math.dist(a["left_center_m"],b["left_center_m"]), .000250000001)
            self.assertLessEqual(math.dist(a["right_center_m"],b["right_center_m"]), .000250000001)
            self.assertGreater(b["path_distance_m"],a["path_distance_m"])
        for s in samples:
            self.assertAlmostEqual((s["left_center_m"][1]+s["right_center_m"][1])/2, -.025, places=9)
        self.assertAlmostEqual(samples[0]["left_center_m"][2]-.0008-output["rim_z_m"], .00025, places=9)
        self.assertAlmostEqual(output["section_preflight"]["pad_to_face_end_margin_m"], .0002, places=9)

    def test_seal_detached_and_unchanged_source(self):
        spec = plan(BRIEF)["spec"]
        baseline = copy.deepcopy(spec)
        first = plan_access(spec)
        sealed = first.pop("policy_sha256")
        self.assertEqual(sealed, hashlib.sha256(json.dumps(first, sort_keys=True, separators=(",", ":"),
                                                         allow_nan=False).encode("utf-8")).hexdigest())
        first["samples"][0]["left_center_m"][0] = 9
        self.assertEqual(plan_access(spec)["policy_sha256"], sealed)
        self.assertEqual(spec, baseline)
        with self.assertRaisesRegex(ValueError, "separate seated insert"):
            plan_access(spec,target_id="stage")
        with self.assertRaises(TypeError):
            plan_access(spec, jaw_size_m=.004)

    def test_face_height_refuses_no_small_jaw_rescue(self):
        spec = plan(BRIEF)["spec"]
        spec["wells"][-1]["depth_m"] = .0048
        self.assertEqual(validate_insert_feature(spec,"scoop_pinchtab")["status"], "eligible_preflight")
        with self.assertRaisesRegex(ValueError, "fixed jaw size"):
            plan_access(spec)


if __name__ == "__main__":
    unittest.main()
