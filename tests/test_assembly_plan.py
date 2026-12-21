"""Pure planner tests. No Blender, command, filesystem or network launch."""
import copy
import json
import math
import unittest

from studio3d.assembly_plan import SCOOP_PINCHTAB, plan, validate_insert_feature, validate_spec


BRIEF = (
    "Create an editable 180 mm porcelain seed-sorting tray with five offset kidney-shaped recesses, "
    "a continuous rim, a flat non-rocking foot, and a separate removable celadon scoop that nests flush "
    "without intersections. Light it with a cloudy window; preserve the eye-level hero and overhead "
    "alternate through material changes."
)


class AssemblyPlanTests(unittest.TestCase):
    def spec(self):
        return plan(BRIEF)["spec"]

    def test_exact_development_scope_and_provenance(self):
        result = plan(BRIEF)
        doc = result["spec"]
        self.assertEqual(result["status"], "supported")
        self.assertEqual(result["brief"], BRIEF)
        self.assertEqual(doc["body"]["length_m"], .18)
        self.assertEqual(doc["units"], "m")
        self.assertEqual(len(doc["wells"]), 5)
        self.assertEqual(doc["insert"]["well_id"], "well_5")
        self.assertIn("180 mm", doc["provenance"]["length_m"])
        self.assertIn("assumptions", doc["provenance"]["other_dimensions"])
        self.assertEqual(set(doc["protection"]), {"stage", "camera_hero", "camera_alternate", "window"})
        self.assertEqual(validate_spec(json.loads(json.dumps(doc))), doc)

    def test_declared_metric_length_changes_only_supported_dimensions(self):
        b = plan(BRIEF.replace("180 mm", "19 cm"))["spec"]
        self.assertEqual(b["body"]["length_m"], .19)
        self.assertGreater(b["body"]["width_m"], .112)
        self.assertEqual(b["body"]["height_m"], .018)
        self.assertEqual(b["insert"]["clearance_m"], .0012)
        self.assertEqual(b["cameras"], self.spec()["cameras"])
        self.assertEqual(validate_spec(b), b)

    def test_equivalent_metric_spellings_and_ambiguous_dimensions(self):
        baseline = self.spec()
        for known in ("180mm", "180-mm", "180‑mm", "18 cm", "0.18 m"):
            with self.subTest(known=known):
                out = plan(BRIEF.replace("180 mm", known))
                self.assertEqual(out["status"], "supported")
                self.assertEqual({k: v for k, v in out["spec"].items() if k != "provenance"},
                                 {k: v for k, v in baseline.items() if k != "provenance"})
        for ambiguous in ("180", "180 mm or 190 mm", "180mm plus 20 mm", "180 mm high", "180 inches"):
            with self.subTest(ambiguous=ambiguous):
                out = plan(BRIEF.replace("180 mm", ambiguous))
                self.assertEqual(out["status"], "native")
                self.assertIsNone(out["spec"])

    def test_native_handoff_never_invents_unsupported_geometry(self):
        for raw in ("Build an editable steel hinge with two offset flanges.",
                    BRIEF.replace("five", "eight"), BRIEF.replace("porcelain", "acrylic"),
                    BRIEF.replace("180 mm", "260 mm"), BRIEF + " Add a rotating tray motor.",
                    BRIEF.replace("Create", "Stop, do not create"),
                    BRIEF.replace("offset kidney-shaped", "round")):
            with self.subTest(raw=raw):
                result = plan(raw)
                self.assertEqual(result["status"], "native")
                self.assertIsNone(result["spec"])
                self.assertEqual(result["brief"], raw)

    def test_independent_manual_spec_not_name_or_exact_count_matching(self):
        doc = self.spec()
        doc["body"].update(id="palette", length_m=.125, width_m=.080, height_m=.014, corner_m=.011)
        doc["wells"] = doc["wells"][:2]
        for i, name in enumerate(("left_dish", "right_nest")):
            doc["wells"][i].update(id=name, center_m=[(-1 if i == 0 else 1)*.024, 0],
                                  size_m=[.036, .035], depth_m=.006)
        doc["insert"].update(id="press_tool", well_id="right_nest", seated_top_m=.014)
        detached = validate_spec(doc)
        self.assertEqual(detached, doc)
        detached["wells"][0]["id"] = "changed"
        self.assertEqual(doc["wells"][0]["id"], "left_dish")

    def test_rejects_out_of_bounds_overlap_and_floor_loss(self):
        original = self.spec()
        for field, value in (("center_m", original["wells"][1]["center_m"]),
                             ("size_m", [.11, .11]), ("depth_m", .017), ("indent", .02)):
            with self.subTest(field=field):
                candidate = copy.deepcopy(original)
                candidate["wells"][0][field] = value
                with self.assertRaises(ValueError):
                    validate_spec(candidate)
        corner = copy.deepcopy(original)
        corner["wells"] = [corner["wells"][0]]
        corner["wells"][0].update(center_m=[.072, .038], size_m=[.030, .030])
        corner["insert"]["well_id"] = corner["wells"][0]["id"]
        with self.assertRaisesRegex(ValueError, "outer wall"):
            validate_spec(corner)

    def test_rejects_malformed_or_ambiguous_specs(self):
        bad = [
            ("units", "mm"), ("schema_version", True), ("run", "arbitrary command"),
            ("protection", ["stage", "camera_hero", "camera_alternate"]),
            ("provenance", {"source": "https://example.invalid/config"}),
            ("provenance", {"script": "open.py"}),
        ]
        for key, value in bad:
            with self.subTest(key=key):
                doc = self.spec()
                doc[key] = value
                with self.assertRaises(ValueError):
                    validate_spec(doc)
        for value in (math.nan, math.inf, -math.inf, True, "0.18", 10**1000):
            doc = self.spec()
            doc["body"]["length_m"] = value
            with self.assertRaises(ValueError):
                validate_spec(doc)
        checks = [
            ("insert", {"well_id": "not_a_well"}), ("insert", {"id": "tray"}),
            ("insert", {"clearance_m": 0}), ("insert", {"seated_top_m": .025}),
            ("body", {"id": "stage"}), ("body", {"id": "well_1"}),
            ("cameras", {"hero_m": self.spec()["cameras"]["alternate_m"]}),
        ]
        for obj, patch in checks:
            with self.subTest(obj=obj, patch=patch):
                doc = self.spec()
                doc[obj].update(patch)
                with self.assertRaises(ValueError):
                    validate_spec(doc)


class InsertFeaturePlanTests(unittest.TestCase):
    @staticmethod
    def source():
        return plan(BRIEF)["spec"]

    def test_opt_in_is_detached_and_does_not_change_default(self):
        source = self.source()
        original = json.dumps(source, sort_keys=True)
        picked = validate_insert_feature(source, SCOOP_PINCHTAB)
        self.assertEqual(picked["status"], "eligible_preflight")
        self.assertEqual((picked["target_id"], picked["well_id"]), ("scoop", "well_5"))
        self.assertEqual(picked["bounds"]["min_rim_margin_m"], .0005)
        self.assertEqual(picked["acceptance"], "experimental_not_adopted")
        self.assertEqual(json.dumps(source, sort_keys=True), original)
        self.assertEqual(self.source(), source)
        self.assertNotIn("feature_id", source)
        self.assertIsNone(plan(BRIEF + " Add scoop_pinchtab automatically.")["spec"])
        invalid = copy.deepcopy(source)
        invalid["feature_id"] = SCOOP_PINCHTAB
        with self.assertRaises(ValueError):
            validate_spec(invalid)

    def test_explicit_named_insert_only(self):
        source = self.source()
        for other in ("tray", "well_5", "stage", "camera_hero", "unidentified", "file://anything"):
            with self.subTest(other=other), self.assertRaises(ValueError):
                validate_insert_feature(source, SCOOP_PINCHTAB, target_id=other)
        for bad_mode in (None, "control", "pinchtab", {"feature":"scoop_pinchtab", "rise_m": 1}):
            with self.subTest(bad_mode=bad_mode), self.assertRaises(ValueError):
                validate_insert_feature(source, bad_mode)

    def test_nominal_preflight_refuses_small_or_shallow_seating(self):
        narrow = self.source()
        narrow["wells"][-1]["size_m"] = [.036, .020]
        validate_spec(narrow)
        with self.assertRaisesRegex(ValueError, "footprint"):
            validate_insert_feature(narrow, SCOOP_PINCHTAB)
        shallow = self.source()
        shallow["wells"][-1]["depth_m"] = .004
        validate_spec(shallow)
        with self.assertRaisesRegex(ValueError, "shallow"):
            validate_insert_feature(shallow, SCOOP_PINCHTAB)

    def test_compatible_renamed_insert_uses_its_nominated_nest(self):
        source = self.source()
        source["insert"].update(id="other_insert", well_id="other_nest")
        source["wells"][-1].update(id="other_nest", size_m=[.058, .030], depth_m=.0064)
        picked = validate_insert_feature(source, SCOOP_PINCHTAB, target_id="other_insert")
        self.assertEqual((picked["target_id"], picked["well_id"]), ("other_insert", "other_nest"))
        self.assertIn("human grip is unverified", picked["limitations"])


if __name__ == "__main__":
    unittest.main()
