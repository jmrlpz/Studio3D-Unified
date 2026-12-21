import json
import unittest

from studio3d.adaptive_plan import after_preview, choose_finish, plan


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


class RealizedPreviewTests(unittest.TestCase):
    def test_auto_diagnostic_then_one_explicitly_recorded_cpu_fallback(self):
        desired = plan(BRIEF, {"image": True})
        three = {"status": "diagnostic", "requested_engine": "auto",
                 "observed_backend": None, "reason": "No browser readback."}
        first = after_preview(desired, three)
        self.assertNotIn("realized_preview", desired)
        self.assertEqual(first["route"], desired["route"])
        self.assertEqual(first["capabilities"], desired["capabilities"])
        receipt = first["realized_preview"]
        self.assertEqual((receipt["route"], receipt["status"], receipt["observed_backend"]),
                         ("three", "diagnostic", None))
        self.assertEqual(receipt["fallback"]["engine"], "blender")
        self.assertEqual(receipt["fallback"]["readiness"], "unverified")
        blender = {"status": "rendered", "attempted_engine": "blender",
                   "observed_backend": "blender-cycles-cpu", "reason": "Readback verified in stage."}
        second = after_preview(first, blender)
        receipt = second["realized_preview"]
        self.assertEqual((receipt["route"], receipt["status"], receipt["observed_backend"]),
                         ("blender", "rendered", "blender-cycles-cpu"))
        self.assertEqual([r["route"] for r in receipt["attempts"]], ["three", "blender"])
        self.assertEqual(second["route"]["requested_engine"], "auto")
        self.assertIsNone(receipt["fallback"])
        self.assertEqual(after_preview(second, blender)["realized_preview"]["status"], "rejected")

    def test_auto_readback_and_failed_fallback_are_not_retried(self):
        desired = plan(BRIEF)
        good = {"status": "rendered", "observed_backend": "three-webgl2"}
        out = after_preview(desired, good)
        self.assertEqual(out["realized_preview"]["route"], "three")
        self.assertEqual(out["realized_preview"]["status"], "rendered")
        self.assertIsNone(out["realized_preview"]["fallback"])
        first = after_preview(desired, {"status": "unavailable"})
        end = after_preview(first, {"status": "unavailable", "attempted_engine": "blender"})
        self.assertEqual(end["realized_preview"]["status"], "unavailable")
        self.assertIsNone(end["realized_preview"]["fallback"])

    def test_explicit_engines_never_substitute(self):
        for requested, other in [("three", "blender"), ("blender", "three")]:
            with self.subTest(requested=requested):
                desired = plan(BRIEF, engine=requested)
                out = after_preview(desired, {"status": "diagnostic", "requested_engine": requested})
                self.assertEqual(out["realized_preview"]["status"], "diagnostic")
                self.assertIsNone(out["realized_preview"]["fallback"])
                swapped = after_preview(desired, {"status": "rendered", "attempted_engine": other,
                                                   "observed_backend": other + "-test"})
                self.assertEqual(swapped["realized_preview"]["status"], "rejected")
                self.assertIsNone(swapped["realized_preview"]["observed_backend"])
                self.assertEqual(swapped["route"]["requested_engine"], requested)

    def test_render_claim_missing_or_wrong_backend_is_rejected(self):
        for backend in (None, "cpu-schematic", "blender-cycles-cpu", "three-graph-only"):
            with self.subTest(backend=backend):
                out = after_preview(plan(BRIEF), {"status": "rendered", "observed_backend": backend})
                self.assertEqual(out["realized_preview"]["status"], "rejected")
                self.assertIsNone(out["realized_preview"]["observed_backend"])

    def test_native_handoff_stays_skipped_and_unrendered(self):
        desired = plan("Build a winding bridge.")
        out = after_preview(desired, {"status": "skipped", "reason": "No fixture."})
        self.assertEqual(out["realized_preview"]["status"], "skipped")
        self.assertEqual(out["realized_preview"]["attempts"], [])
        self.assertIsNone(out["realized_preview"]["fallback"])


class ScopedFinishTests(unittest.TestCase):
    @staticmethod
    def observation():
        return {
            "kind": "weak_directional_finish", "status": "observed",
            "asset_id": "upright", "observation": "The brass face lacks a consistent lengthwise machining cue.",
            "artifact": {"view": "hero", "size_px": [256, 192], "bbox_xyxy_px": [120, 42, 133, 109],
                         "sha256": "a" * 64, "scene_sha256": "b" * 64, "receipt_sha256": "c" * 64},
            "capture": {"status": "rendered", "observed_backend": "blender-cycles-cpu",
                        "contact_pass": True, "elapsed_s": 3.2},
        }

    def test_bound_weak_finish_proposes_one_native_only_derivative(self):
        desired = plan(BRIEF)
        out = choose_finish(desired, [self.observation(), self.observation()])
        self.assertEqual(out["status"], "proposed")
        self.assertEqual(out["preset"], {"kind": "brushed_metal", "asset_id": "upright",
                                        "axis": "z", "spacing_m": .0002})
        self.assertEqual(out["max_attempts"], 1)
        self.assertEqual(out["accepted_state"], "unchanged")
        self.assertEqual(out["comparison"]["views"], ["hero", "alternate"])
        self.assertEqual(out["evidence"]["observed_cost"]["wall_seconds"], 3.2)
        self.assertNotEqual(out["estimated_cost"], out["evidence"]["observed_cost"])
        self.assertIn("not the finish experiment", out["evidence"]["observed_cost"]["scope"])
        self.assertEqual(desired["route"]["requested_engine"], "auto")
        self.assertNotIn("preset", desired)

    def test_no_shader_for_unmeasured_or_unbound_evidence(self):
        for field, bad in [
            ("kind", "render_failed"), ("status", "unknown"), ("asset_id", "base"),
            ("observation", ""), ("artifact", {}), ("capture", {}),
        ]:
            row = self.observation()
            row[field] = bad
            with self.subTest(field=field):
                self.assertIsNone(choose_finish(plan(BRIEF), [row])["preset"])
        for field, bad in [("status", "diagnostic"), ("contact_pass", False),
                           ("observed_backend", "three-webgl2")]:
            row = self.observation()
            row["capture"][field] = bad
            with self.subTest(capture=field):
                self.assertIsNone(choose_finish(plan(BRIEF), [row])["preset"])
        for field, bad in [("sha256", "missing"), ("scene_sha256", ""), ("view", "withheld"),
                           ("bbox_xyxy_px", [1, 1, 300, 180])]:
            row = self.observation()
            row["artifact"][field] = bad
            with self.subTest(artifact=field):
                self.assertIsNone(choose_finish(plan(BRIEF), [row])["preset"])
        self.assertIsNone(choose_finish(plan(BRIEF), [])["preset"])

    def test_no_shader_for_explicit_three_or_native_handoff(self):
        rows = [self.observation()]
        self.assertIsNone(choose_finish(plan(BRIEF, engine="three"), rows)["preset"])
        self.assertIsNone(choose_finish(plan("Make a spinning motor."), rows)["preset"])
        self.assertEqual(choose_finish(plan(BRIEF, engine="blender"), rows)["requested_engine"], "blender")

    def test_no_shader_for_protected_target(self):
        desired = plan(BRIEF)
        desired["brief"]["constraints"]["protected"].append("upright")
        self.assertIsNone(choose_finish(desired, [self.observation()])["preset"])


if __name__ == "__main__":
    unittest.main()
