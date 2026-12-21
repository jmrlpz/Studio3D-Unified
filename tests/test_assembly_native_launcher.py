"""Launcher/receipt unit tests; stand-in invoke never claims actual rendering."""
import json
import math
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from PIL import Image, ImageDraw, PngImagePlugin

from studio3d import assembly_native as native
from studio3d.base import digest


def specimen():
    return {"body": {"id": "piece"}, "insert": {"id": "nest"},
            "cameras": {"hero_m":[.2,-.25,.1], "alternate_m":[0,0,.3],
                        "aim_m":[0,0,.015], "lens_mm":55},
            "protection": ["stage","camera_hero","camera_alternate","window"]}


def reopened(doc):
    cameras = {}
    for name in ("hero", "alternate"):
        eye=doc["cameras"][name+"_m"]
        delta=[a-b for a,b in zip(doc["cameras"]["aim_m"],eye)]
        cameras["camera_"+name]={"center_m":eye,"lens_mm":55,"forward":[v/math.hypot(*delta) for v in delta]}
    return dict(unit_system="METRIC", scale_length=1, engine="CYCLES", cycles_device="CPU",
                meshes={"piece":{"data":"body_mesh","faces":100},"nest":{"data":"scoop_mesh","faces":20,
                    "hide_render":False,"hide_viewport":False,"hidden_in_layer":False}},
                scene_objects=doc["protection"], cameras=cameras,render_controls={
                    "dimensions_px":[256,192],"percentage":100,"samples":24,"threads":3})


def png(file, x, metadata=None):
    image=Image.new("RGB",(256,192),"white")
    ImageDraw.Draw(image).rectangle((x,22,x+25,91),fill="navy")
    image.save(file,pnginfo=metadata)


class LauncherTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name).resolve()
        (self.root/"adapters").mkdir()
        (self.root/"adapters"/"assembly_native.py").touch()
        self.out=self.root/"generated"
        self.out.mkdir()
        self.src=self.root/"input.json"
        self.doc=specimen()
        self.src.write_text(json.dumps(self.doc))
        self.validator=SimpleNamespace(validate_spec=lambda doc: doc)

    def test_stand_in_invocation_keeps_separator_and_reopens(self):
        calls=[]
        def process(argv, timeout):
            calls.append(list(map(str,argv)))
            if len(calls)==1:
                (self.out/"assembly.blend").write_bytes(b"test double file")
                (self.out/"measurements.json").write_text("{}")
                png(self.out/"hero.png",20)
                png(self.out/"alternate.png",60)
                return "adapter test double"
            return "ASSEMBLY_READBACK "+json.dumps(reopened(self.doc))
        with patch.object(native,"ROOT",self.root), patch.object(native,"invoke",process), patch.dict(
            sys.modules, {"studio3d.assembly_plan":self.validator}
        ):
            result=native.build_native(self.src,self.out)
        self.assertEqual(result["status"],"rendered")
        self.assertIn("--disable-autoexec",calls[0])
        self.assertIn("--disable-autoexec",calls[1])
        self.assertEqual(calls[0][-4:],["--",str(self.out/"assembly-spec.json"),str(self.out),"render"])
        self.assertIn(str(self.out/"assembly.blend"),calls[1])
        record=json.loads((self.out/result["artifacts"]["receipt"]).read_text())
        self.assertEqual(record["source_sha256"],digest(self.out/"assembly.blend"))
        self.assertTrue(record["source_reopened"])
        self.assertEqual(set(record["images"]),{"hero","alternate"})

    def test_validation_precedes_invocation_and_invalid_out_stays_untouched(self):
        def bad(_):
            raise ValueError("unsupported specification")
        with patch.object(native,"ROOT",self.root), patch.object(native,"invoke",side_effect=AssertionError), patch.dict(
            sys.modules, {"studio3d.assembly_plan":SimpleNamespace(validate_spec=bad)}
        ):
            with self.assertRaisesRegex(ValueError,"unsupported"):
                native.build_native(self.src,self.out,render=False)
        self.assertEqual(list(self.out.iterdir()),[])

    def test_different_file_metadata_does_not_make_different_view(self):
        metadata=PngImagePlugin.PngInfo()
        metadata.add_text("different","metadata")
        png(self.out/"hero.png",20)
        png(self.out/"alternate.png",20,metadata)
        self.assertNotEqual(digest(self.out/"hero.png"),digest(self.out/"alternate.png"))
        with self.assertRaisesRegex(ValueError,"Duplicate decoded"):
            native._verify_images(self.out)

    def test_readback_rejects_aim_and_shared_mesh(self):
        record=reopened(self.doc)
        record["cameras"]["camera_hero"]["forward"]=[0,0,1]
        with self.assertRaisesRegex(ValueError,"aim disagrees"):
            native._verify_reopen(self.doc,"ASSEMBLY_READBACK "+json.dumps(record))
        record=reopened(self.doc)
        record["meshes"]["nest"]["data"]="body_mesh"
        with self.assertRaisesRegex(ValueError,"separate editable"):
            native._verify_reopen(self.doc,"ASSEMBLY_READBACK "+json.dumps(record))


    def test_optional_capture_alias_and_closed_experiment_tokens(self):
        with self.assertRaisesRegex(ValueError,"Unsupported assembly experiment"):
            native.build_native(self.src,self.out,experiment="--python")
        with self.assertRaisesRegex(ValueError,"needs render"):
            native.build_native(self.src,self.out,render=False,include_empty=True)
        calls=[]
        def process(argv, timeout):
            calls.append(list(map(str,argv)))
            if len(calls)==1:
                (self.out/"assembly.blend").write_bytes(b"stand-in")
                (self.out/"measurements.json").write_text(json.dumps({"views":{"alternate_empty":"alternate-empty.png"}}))
                for name,x in (("hero",20),("alternate",60),("alternate-empty",90)):
                    png(self.out/(name+".png"),x)
                return "adapter test double"
            return "ASSEMBLY_READBACK "+json.dumps(reopened(self.doc))
        with patch.object(native,"ROOT",self.root), patch.object(native,"invoke",process), patch.dict(
            sys.modules, {"studio3d.assembly_plan":self.validator}
        ):
            result=native.build_native(self.src,self.out,experiment="porcelain_readability",include_empty=True)
        self.assertEqual(calls[0][-3:],["render","porcelain_readability","seated_and_empty"])
        self.assertEqual(result["status"],"rendered")
        self.assertEqual(result["artifacts"]["alternate_empty"],"alternate-empty.png")
        record=json.loads((self.out/"receipt.json").read_text())
        self.assertEqual(record["hashes"]["alternate_empty"],digest(self.out/"alternate-empty.png"))
        self.assertIn("look_sha256",record)

    def test_hidden_reopened_scoop_is_ineligible(self):
        record=reopened(self.doc)
        record["meshes"]["nest"]["hide_render"]=True
        with self.assertRaisesRegex(ValueError,"not visible"):
            native._verify_reopen(self.doc,"ASSEMBLY_READBACK "+json.dumps(record))

    def test_named_scoop_variant_requires_eligibility_and_independent_connected_reopen(self):
        allowed = []
        calls = []
        def eligibility(spec, feature_id, *, target_id):
            allowed.append((feature_id,target_id))
            return {"feature_id":feature_id,"target_id":target_id}
        def process(argv, timeout):
            calls.append(list(map(str,argv)))
            if len(calls) == 1:
                (self.out/"assembly.blend").write_bytes(b"test double")
                (self.out/"measurements.json").write_text(json.dumps(
                    {"experiment":"scoop_pinchtab","insert":{"feature":{"id":"scoop_pinchtab"}}}))
                return "build test double"
            found = reopened(self.doc)
            found.update(saved_state="seated",saved_insert_id="nest")
            found["meshes"]["nest"].update(evaluated_connected_components=2,
                evaluated_open_edges=0,evaluated_nonmanifold_edges=0,evaluated_degenerate_faces=0)
            return "ASSEMBLY_READBACK " + json.dumps(found)
        planner=SimpleNamespace(validate_spec=self.validator.validate_spec,validate_insert_feature=eligibility)
        with patch.object(native,"ROOT",self.root), patch.object(native,"invoke",process), patch.dict(
            sys.modules, {"studio3d.assembly_plan":planner}
        ):
            result=native.build_native(self.src,self.out,render=False,experiment="scoop_pinchtab")
        self.assertEqual(allowed,[("scoop_pinchtab","nest")])
        self.assertEqual(calls[0][-3:],["mesh","scoop_pinchtab","seated"])
        self.assertEqual(result["status"],"partial")
        self.assertIsNone(result["observed_backend"])
        archive=json.loads((self.out/result["artifacts"]["receipt"]).read_text())
        self.assertEqual(archive["failed_step"],"experimental scoop topology")
        self.assertTrue(archive["source_reopened"])
        self.assertEqual(archive["feature_eligibility"]["feature_id"],"scoop_pinchtab")

    def test_access_probe_refuses_render_and_unknown_relief_before_subprocess(self):
        with patch.object(native,"invoke",side_effect=AssertionError("must not launch")):
            with self.assertRaisesRegex(ValueError,"mesh-only"):
                native.build_native(self.src,self.out,experiment="scoop_access_probe")
            with self.assertRaisesRegex(ValueError,"Unsupported"):
                native.build_native(self.src,self.out,render=False,experiment="scoop_access_relief")
        self.assertEqual(list(self.out.iterdir()),[])

    def test_access_binding_rejects_mismatched_lock_and_unproven_clear(self):
        policy = dict(policy_id="scoop_access_jaws_v1",policy_sha256="p",samples=[{},{}])
        observation = dict(access=dict(schema_version=1,plan_sha256="q",
            policy_id="scoop_access_jaws_v1",source_sha256="s",status="blocked",
            samples=[{}],first_block={"sample":0},relief_decision="stop"))
        with self.assertRaisesRegex(ValueError,"locked policy"):
            native._bind_access_observation(observation,policy,"s")
        observation["access"]["plan_sha256"]="p"
        self.assertEqual(native._bind_access_observation(observation,policy,"s")["status"],"blocked")
        observation["access"].update(status="pass",first_block=None)
        with self.assertRaisesRegex(ValueError,"complete-clear"):
            native._bind_access_observation(observation,policy,"s")
