"""Isolated receipt mutations, not synthetic claims of native rendering."""

from copy import deepcopy
import math
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from PIL import Image

from studio3d.adaptive_craft import build
from studio3d.adaptive_direction import review_finish
from studio3d.base import digest, hashes, read, stamp, write


class TestFinishDirection(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        self.a, self.b = root / "control", root / "candidate"
        self.scene = build({"route": {"kind": "bench_stand"}})["scene"]
        self.scene["objects"][2]["center_m"][2] = .061
        self.recipe = dict(kind="brushed_metal", asset_id="upright", axis="z", spacing_m=.0002)
        for path, intervention in ((self.a, None), (self.b, self.recipe)):
            self.fixture_stage(path, intervention)
        self.sha = digest(self.a / "scene.json")

    def fixture_stage(self, path, recipe):
        path.mkdir()
        write(path / "scene.json", self.scene)
        # The gate is tested on isolated structured witnesses, not on
        # executable .blend content. The real pipeline verifies native reopen.
        (path / "workshop.blend").write_bytes(b"receipt fixture; not a Blender file")
        surface = {name: {"graph": "original"} for name in ("base", "stage", "upright")}
        if recipe:
            surface["upright"] = {"graph": "longitudinal treatment"}
        readback = dict(units="m", coordinates="right-handed Z-up",
                        setup="fresh-process, autoexec disabled",
                        material_graphs=surface, meshes={"bounds": "unchanged"},
                        contacts=[dict(above="upright", below="base", coverage="complete",
                                       contact_pass=True, min_gap_m=0, max_gap_m=0)],
                        finish={**recipe, "consumers": ["upright"], "verified": True,
                                "characteristic_spacing_m": recipe["spacing_m"],
                                "texture_basis": "applied local object metres"} if recipe else None)
        captures = {}
        for i, (view, eye) in enumerate((("hero", self.scene["eye_m"]),
                                         ("alternate", self.scene["alternate_m"]))):
            look = self.scene["look_m"]
            back = [(a - b) / math.dist(eye, look) for a, b in zip(eye, look)]
            horizontal = math.hypot(*back[:2])
            right = [-back[1] / horizontal, back[0] / horizontal, 0]
            up = [-back[2] * right[1], back[2] * right[0],
                  back[0] * right[1] - back[1] * right[0]]
            matrix = [[*row] for row in zip(right, up, back, eye)] + [[0, 0, 0, 1]]
            captures[view] = dict(camera_world_matrix=matrix,
                lens_mm=48, camera_clip_m=[.001, 100], frame=1, projection="PERSP",
                sensor_mm=[36, 24], sensor_fit="AUTO", sensor_shift=[0, 0],
                key={"position_m": self.scene["key_m"]}, sky=self.scene["sky"],
                width=8, height=8, device="CPU", engine="CYCLES", samples=16, seed=37,
                exposure=0, color_transform="AgX", look="None", gamma=1,
                denoising=True, adaptive_sampling=False, pixel_aspect=[1, 1])
            Image.new("RGB", (8, 8), (16+i, 7+int(bool(recipe)), 12)).save(path / f"{view}.png")
        write(path / "readback.json", readback)
        write(path / "captures.json", captures)
        write(path / "receipt.json", dict(schema_version=1, comparison=True,
                                          observed_backend="blender-cycles-cpu",
                                          scene_sha256=digest(path / "scene.json"),
                                          scene_stamp=stamp(self.scene), finish=recipe,
                                          native=readback, captures=captures,
                                          hashes=hashes(path, [p.name for p in path.iterdir()])))

    def evidence(self):
        return dict(status="measured", bindings=dict(
            scene_sha256=self.sha, control_receipt_sha256=digest(self.a / "receipt.json"),
            candidate_receipt_sha256=digest(self.b / "receipt.json"),
            views={view: dict(control_png_sha256=digest(self.a / f"{view}.png"),
                              candidate_png_sha256=digest(self.b / f"{view}.png"))
                   for view in ("hero", "alternate")}),
            views={view: dict(upright=dict(mean_abs_rgb8_code_delta=.35))
                   for view in ("hero", "alternate")})

    def amend(self, name, key, fn, *, stage=None):
        stage = self.b if stage is None else stage
        data = read(stage / name)
        fn(data)
        write(stage / name, data)
        receipt = read(stage / "receipt.json")
        receipt[key] = data
        receipt["hashes"][name] = digest(stage / name)
        write(stage / "receipt.json", receipt)

    def review(self, metrics=None, pin=None):
        return review_finish(self.a, self.b, self.evidence() if metrics is None else metrics,
                             expected_scene_sha256=self.sha if pin is None else pin)

    def test_scoped_fixture_is_only_eligible_for_user_review(self):
        snapshot = {p: digest(p) for stage in (self.a, self.b) for p in stage.iterdir()}
        verdict = self.review()
        self.assertEqual(verdict["status"], "eligible_for_review", verdict)
        self.assertEqual(verdict["artistic_review"], "pending")
        self.assertIsNone(verdict["aligned_score"])
        self.assertEqual(verdict["accepted_state"], "unchanged")
        self.assertEqual({p: digest(p) for p in snapshot}, snapshot)

    def test_protected_material_edit_is_rejected_even_if_stamped(self):
        self.amend("readback.json", "native",
                   lambda data: data["material_graphs"]["base"].update(graph="unauthorized"))
        result = self.review()
        self.assertEqual(result["status"], "rejected")
        self.assertIn("non-target native material", result["reason"])
        self.assertEqual(result["accepted_state"], "unchanged")
        self.assertIsNone(result["aligned_score"])

    def test_wrong_lens_and_camera_reject_before_scores(self):
        original = read(self.b / "captures.json")
        for key, fn in (
                ("lens", lambda d: d["alternate"].update(lens_mm=62.)),
                ("camera", lambda d: d["hero"]["camera_world_matrix"][0].__setitem__(3, .35)),
                ("frame", lambda d: d["hero"].update(frame=2))):
            with self.subTest(key=key):
                self.amend("captures.json", "captures", fn)
                result = self.review()
                self.assertEqual(result["status"], "rejected")
                self.assertIsNone(result["aligned_score"])
                self.amend("captures.json", "captures", lambda d: d.update(deepcopy(original)))

    def test_unverified_or_wrong_scale_recipe_is_rejected(self):
        self.amend("readback.json", "native",
                   lambda d: d["finish"].update(texture_basis="generated, normalized"))
        result = self.review()
        self.assertEqual(result["status"], "rejected")
        self.assertIn("metre-scaled", result["reason"])

    def test_equal_but_misdirected_cameras_or_lights_reject_against_pinned_scene(self):
        before = read(self.a / "captures.json")

        def yaw(data):
            pose = data["hero"]["camera_world_matrix"]
            c, s = math.cos(math.radians(10)), math.sin(math.radians(10))
            for axis in range(3):
                x, y = pose[0][axis], pose[1][axis]
                pose[0][axis], pose[1][axis] = c*x - s*y, s*x + c*y

        def move_key(data):
            data["hero"]["key"]["position_m"][0] += .01

        for reason, alter in (("aim or roll", yaw), ("light position", move_key)):
            with self.subTest(reason=reason):
                for stage in (self.a, self.b):
                    self.amend("captures.json", "captures", alter, stage=stage)
                after = self.review()
                self.assertEqual(after["status"], "rejected", after)
                self.assertIn(reason, after["reason"])
                self.assertEqual(after["accepted_state"], "unchanged")
                self.assertIsNone(after["aligned_score"])
                for stage in (self.a, self.b):
                    self.amend("captures.json", "captures",
                               lambda d: d.update(deepcopy(before)), stage=stage)

    def test_missing_stale_and_noop_crop_evidence_do_not_pass(self):
        self.assertEqual(self.review({}, None)["status"], "inconclusive")
        self.assertEqual(self.review(pin="f"*64)["status"], "rejected")
        obs = self.evidence()
        obs["bindings"]["views"]["hero"]["control_png_sha256"] = "f"*64
        self.assertEqual(self.review(obs)["status"], "rejected")
        obs = self.evidence()
        for stats in obs["views"].values():
            stats["upright"]["mean_abs_rgb8_code_delta"] = 0.0
        self.assertEqual(self.review(obs)["status"], "inconclusive")
        (self.b / "hero.png").write_bytes(b"changed")
        self.assertEqual(self.review()["status"], "rejected")
