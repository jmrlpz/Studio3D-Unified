import json
import unittest

from studio3d.adaptive_plan import plan


BRIEF = (
    "Make a bench inspection stand for a small clockmaker’s workshop. "
    "Keep its brushed brass upright fixed to a dark timber base; "
    "show the joint clearly in an interactive tabletop review."
)


def step(doc, name):
    return next(row for row in doc["route"]["steps"] if row["id"] == name)


class AdaptivePlanTests(unittest.TestCase):
    def test_common_brief_has_four_parts_and_preserves_fixed_scope(self):
        doc = plan(BRIEF)
        self.assertEqual(doc["route"]["kind"], "bench_stand")
        self.assertEqual(set(doc["brief"]), {"intent", "physical_world", "constraints", "verification"})
        self.assertEqual(doc["brief"]["intent"]["request"], BRIEF)
        self.assertEqual(doc["scene_contract"], "schemas/Scene.v1.json")
        self.assertEqual(doc["brief"]["physical_world"]["base_size_m"], [0.120, 0.070, 0.016])
        self.assertEqual(doc["brief"]["constraints"]["protected"], ["base", "stage", "camera", "lights"])
        self.assertEqual(doc["brief"]["verification"]["contact_tolerance_m"], 0.0002)
        self.assertEqual(set(doc["capabilities"]), {"video", "image", "coding", "spatial", "context"})
        self.assertTrue(all(row["status"] == "unknown" for row in doc["capabilities"].values()))
        self.assertEqual(json.loads(json.dumps(doc)), doc)

    def test_ordinary_supported_paraphrase(self):
        brief = (
            "Please build a compact tabletop inspection stand for a clockmaker's bench.\n"
            "Seat the brushed brass upright flush on the dark wood base. "
            "Clearly show the joint in an interactive preview."
        )
        self.assertEqual(plan(brief)["route"]["kind"], "bench_stand")

    def test_unknown_extra_or_conflicting_requirements_do_not_get_fixture(self):
        for brief in [
            "Build a camera crane for a railway scene. Use the brass finish as in a stand.",
            BRIEF + " Add a second steel arm.",
            BRIEF.replace("a dark timber base", "a rotating dark timber base"),
            BRIEF.replace("a dark timber base", "a dark timber base 300 mm wide"),
            BRIEF.replace("fixed to", "floating over"),
            BRIEF.replace("Make a", "Do not make a"),
            BRIEF.replace("brushed brass", "polished brass"),
            BRIEF.replace("tabletop review", "tabletop review with an animated explosion"),
            BRIEF.replace("for a small clockmaker’s workshop", "for a small clockmaker’s workshop and add a crane"),
        ]:
            with self.subTest(brief=brief):
                doc = plan(brief)
                self.assertEqual(doc["route"]["kind"], "native")
                self.assertIsNone(doc["scene_contract"])
                self.assertEqual(doc["brief"]["intent"]["request"], brief)

    def test_capability_states_ignore_model_names_and_untrusted_confidence(self):
        p = {
            "model": "a famous video model",
            "coding": False,
            "spatial": "limited",
            "image": {"status": "available", "evidence": "caller declaration", "confidence": "verified"},
            "context": {"status": ["available"]},
        }
        doc = plan(BRIEF, p)
        caps = doc["capabilities"]
        self.assertEqual([caps[k]["status"] for k in ("video","coding","spatial","image","context")],
                         ["unknown","unavailable","limited","available","unknown"])
        self.assertEqual(caps["image"]["evidence"]["source"], "caller_declaration")
        self.assertEqual(caps["image"]["confidence"], "low")
        self.assertIsNone(caps["image"]["override"])
        self.assertEqual(step(doc, "inspect_still")["route"], "direct")
        self.assertEqual(step(doc, "inspect_motion")["route"], "compensated")

    def test_direct_video_requires_positive_declaration_and_preference(self):
        self.assertEqual(step(plan(BRIEF, {"video": True}), "inspect_motion")["route"], "structured")
        self.assertEqual(step(plan(BRIEF, {"prefer_direct_video": True}), "inspect_motion")["route"], "structured")
        p = {"video": True, "prefer_direct_video": True}
        self.assertEqual(step(plan(BRIEF, p), "inspect_motion")["route"], "direct")
        self.assertIn("read failure", step(plan(BRIEF, p), "inspect_motion")["fallback"])

    def test_native_fast_path_if_coding_and_spatial_declared(self):
        doc = plan("Model a ceramic teapot.", {"coding": True, "spatial": "available"}, "blender")
        self.assertEqual(doc["route"]["requested_engine"], "blender")
        self.assertEqual(step(doc, "author")["route"], "direct")
        self.assertEqual(doc["route"]["kind"], "native")
        self.assertIsNone(doc["scene_contract"])

    def test_malformed_profile_engine_and_input(self):
        for args in [(" ",), (None,), ("a" * 16385,), (BRIEF, []), (BRIEF, None, "vulkan")]:
            with self.subTest(args=args), self.assertRaises(ValueError):
                plan(*args)


if __name__ == "__main__":
    unittest.main()
