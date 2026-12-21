from copy import deepcopy
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from adapters import assembly_look


SPEC = dict(kind="recessed_plate", units="m", body={"id": "body"},
            insert={"id": "removable"},
            protection=["stage", "camera_hero", "camera_alternate", "window"])


def mesh(name, users=1):
    return SimpleNamespace(name=name, type="MESH", data=SimpleNamespace(users=users))


class AssemblyLookTest(TestCase):
    def test_recipe_uses_separate_dielectrics_and_same_clay_lighting(self):
        spec = deepcopy(SPEC)
        finish = assembly_look.describe_look(spec)
        clay = assembly_look.describe_look(spec, mode="clay")
        for field in ("window", "ambient", "display", "exposure_ev"):
            self.assertEqual(finish[field], clay[field])
        window = finish["window"]
        self.assertEqual(window["kind"], "AREA")
        self.assertGreater(window["height_m"], window["width_m"])
        self.assertEqual(window["aim_m"][2], window["location_m"][2])
        for asset, role in (("body", "porcelain"), ("removable", "celadon")):
            surf = finish["surfaces"][asset]
            self.assertEqual(surf["role"], role)
            self.assertTrue(.24 <= surf["roughness"] <= .40)
            self.assertTrue(1.4 <= surf["ior"] <= 1.55)
            self.assertLess(surf["coat_weight"], .22)
            self.assertEqual(clay["surfaces"][asset]["role"], "clay")
        self.assertEqual(spec, SPEC)
        finish["window"]["aim_m"][0] = 42
        self.assertEqual(assembly_look.describe_look(spec)["window"]["aim_m"][0], 0)

    def test_tune_targets_only_private_meshes_and_captures_cameras(self):
        objects = {name: mesh(name) for name in ("body", "removable", "stage")}
        objects["camera_hero"] = SimpleNamespace(
            type="CAMERA", matrix_world=[[int(i == j) for i in range(4)] for j in range(4)],
            data=SimpleNamespace(type="PERSP", lens=55, sensor_width=36, sensor_height=24,
                                 shift_x=0, shift_y=0))
        scene = SimpleNamespace(objects=objects)
        calls = []

        def assign(name, obj, recipe):
            calls.append((name, obj, recipe["role"]))
            return dict(material_id=name + " material",
                        assigned_base_color_linear=list(recipe["color_linear"]))

        with (patch.object(assembly_look, "_assign_material", side_effect=assign),
              patch.object(assembly_look, "_bind_world", return_value={}),
              patch.object(assembly_look, "_bind_window", return_value={})):
            result = assembly_look.tune_scene(scene, SPEC, objects)
        self.assertEqual([(name, role) for name, _, role in calls],
                         [("body", "porcelain"), ("removable", "celadon")])
        self.assertEqual([obj for _, obj, _ in calls], [objects["body"], objects["removable"]])
        self.assertEqual(result["camera_controls"]["camera_hero"]["lens_mm"], 55)
        self.assertEqual(result["surfaces"]["removable"]["material_id"], "removable material")
        self.assertEqual(scene.objects["camera_hero"].data.shift_x, 0)

    def test_porcelain_experiment_differs_only_in_linear_body_albedo(self):
        original = assembly_look.describe_look(SPEC)
        candidate = assembly_look.describe_look(SPEC, experiment="porcelain_readability")
        body_before = original["surfaces"]["body"]["color_linear"]
        body_after = [value * .76 for value in body_before]
        delta = candidate["controlled_change"]
        self.assertEqual(delta, dict(asset_id="body", physical_field="base_color_linear",
                                     scale=.76, original=body_before, candidate=body_after))
        self.assertEqual(candidate["surfaces"]["body"]["color_linear"], body_after)
        candidate["surfaces"]["body"]["color_linear"] = body_before
        candidate.update(experiment="control", controlled_change=None)
        self.assertEqual(candidate, original)
        self.assertEqual(body_before, [.72, .681, .607])

    def test_prohibits_unallowlisted_or_combined_clay_experiment(self):
        for opts in (dict(experiment="paint_scoop"),
                     dict(mode="clay", experiment="porcelain_readability")):
            with self.subTest(opts=opts):
                with self.assertRaisesRegex(ValueError, "allowlisted"):
                    assembly_look.describe_look(SPEC, **opts)

    def test_protected_or_aliased_or_shared_target_refuses_before_bpy_operations(self):
        protected = deepcopy(SPEC)
        protected["body"]["id"] = "stage"
        with self.assertRaisesRegex(ValueError, "non-protected"):
            assembly_look.describe_look(protected)
        with self.assertRaisesRegex(ValueError, "metric"):
            assembly_look.describe_look(SPEC | {"units": "mm"})
        for body in (mesh("stage"), mesh("body", users=2)):
            objects = dict(body=body, removable=mesh("removable"))
            scene = SimpleNamespace(objects=objects)
            with self.subTest(name=body.name, users=body.data.users):
                with self.assertRaisesRegex(ValueError, "privately editable"):
                    assembly_look.tune_scene(scene, SPEC, objects)
