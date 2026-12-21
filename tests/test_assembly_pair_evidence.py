"""Pure archive-contract tests; synthetic rasters/receipts are not Blender output."""
import hashlib
import math
from pathlib import Path
import tempfile
import unittest

from PIL import Image, ImageDraw

from studio3d.assembly_evidence import compare_assembly_pair
from studio3d.base import digest,write
from test_assembly_evidence import _synthetic


def _stage(root, variant, *, rotated=False, samples=24):
    spec,m=_synthetic()
    spec["wells"][0].update(center_m=[0,0],size_m=[.039,.022],indent=.17)
    root.mkdir()
    mode="control" if variant==0 else "porcelain_readability"
    role=m.pop("runtime_receipt")["reopen"]
    role["version"]="synthetic"
    role["render_controls"]={"dimensions_px":[256,192],"percentage":100,"samples":samples,"seed":37,
                             "denoise":False,"adaptive_sampling":False,"view_transform":"AgX","exposure_ev":0}
    name=spec["body"]["id"]
    scoop=spec["insert"]["id"]
    old=[.72,.681,.607]
    now=[x*.76 for x in old] if variant else list(old)
    role["meshes"]={name:{"materials":[{"id":"p","base_color":now+[1],"roughness":.3}]},
                    scoop:{"hide_render":False,"hide_viewport":False,"hidden_in_layer":False,
                           "materials":[{"id":"s","base_color":[.1,.2,.3,1]}]}}
    cameras=m["controls"]["cameras"]
    for cam,value in cameras.items():
        saved=role["cameras"][cam]
        f=saved["forward"]
        right0=[f[1],-f[0],0]
        norm=math.hypot(*right0)
        right=[v/norm for v in right0] if norm else [1,0,0]
        up=[right[1]*f[2]-right[2]*f[1],right[2]*f[0]-right[0]*f[2],right[0]*f[1]-right[1]*f[0]]
        if rotated:
            right=[-x for x in right]
            up=[-x for x in up]
        pos=value["position_m"]
        matrix=[[right[i],up[i],-f[i],pos[i]] for i in range(3)]+[[0,0,0,1]]
        pins={"matrix_world":matrix,"sensor_mm":[36,24],"sensor_fit":"AUTO","shift":[0,0],"projection":"PERSP"}
        value.update(pins)
        saved.update(pins)
    m["renderer"]={"engine":"CYCLES","device":"CPU","width":256,"height":192,"samples":samples,
                   "seed":37,"denoising":False,"adaptive_sampling":False,"color_transform":"AgX",
                   "exposure":0,"gamma":1,"film_transparent":False,"pixel_aspect":[1,1],"frame":1}
    m["look"]={"experiment":mode,
               "controlled_change":{"asset_id":name,"physical_field":"base_color_linear","scale":.76,
                                    "original":old,"candidate":now} if variant else None,
               "surfaces":{name:{"role":"porcelain","material_id":"p","color_linear":now,
                                 "assigned_base_color_linear":now,"roughness":.3},
                           scoop:{"role":"celadon","material_id":"s","color_linear":[.1,.2,.3]}}}
    m["experiment"]=mode
    m["views"]={"hero":"hero.png","alternate":"alternate.png","alternate_empty":"alternate-empty.png"}
    m["capture_states"]={}
    m["states"]={"empty_well":{"id":"empty_well","source_saved":False,"scoop_id":scoop,
                               "only_changed_property":"scoop.hide_render","capture":"alternate_empty",
                               "matched_to":"alternate","restored_scoop_visible":True}}
    for view in m["views"]:
        camera="camera_hero" if view=="hero" else "camera_alternate"
        empty=view=="alternate_empty"
        m["capture_states"][view]={"state":"empty_well" if empty else "seated","camera_id":camera,
                                  "camera":cameras[camera],"frame":1,"scoop_hide_render":empty}
    write(root/"assembly-spec.json",spec)
    write(root/"measurements.json",m)
    (root/"assembly.blend").write_bytes(f"synthetic source {variant}".encode())
    files={"spec":"assembly-spec.json","source":"assembly.blend","measurements":"measurements.json"}
    images={}
    for i,(view,name) in enumerate(m["views"].items()):
        im=Image.new("RGB",(256,192),(120,120,120))
        ImageDraw.Draw(im).rectangle((10,10,160,160),fill=(180+i*10-variant*5,150,150))
        im.save(root/name)
        images[view]={"dimensions_px":[256,192],"decoded_rgb_sha256":hashlib.sha256(im.tobytes()).hexdigest(),
                      "png_sha256":digest(root/name)}
        files[view]=name
    hashes={key:digest(root/name) for key,name in files.items()}
    write(root/"receipt.json",{"schema_version":1,"status":"rendered","mode":"render",
         "observed_backend":"blender-cycles-cpu","experiment":mode,"include_empty":True,
         "input_sha256":"1"*64,"adapter_sha256":"2"*64,"geometry_sha256":"3"*64,"look_sha256":"4"*64,
         "hashes":hashes,"spec_sha256":hashes["spec"],"source_sha256":hashes["source"],
         "images":images,"reopen":role,"source_reopened":True})


class AssemblyPairEvidenceTest(unittest.TestCase):
    def _check(self, *, rotated=False, samples=24, stale=False):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t).resolve()
            a,b,o=[root / p for p in ("control","candidate","out")]
            _stage(a,0,rotated=rotated)
            _stage(b,1,rotated=rotated,samples=samples)
            if stale:
                (b/"alternate.png").write_bytes((a/"alternate.png").read_bytes())
            o.mkdir()
            return compare_assembly_pair(a,b,o)

    def test_bound_control_pair_does_not_approve_art(self):
        r=self._check()
        self.assertEqual(r["status"],"eligible")
        self.assertEqual(r["visual_review"],"pending")
        self.assertEqual(r["accepted_state"],"unchanged")
        self.assertEqual(r["display"]["status"],"not_sampled")

    def test_matching_rotated_pair_still_conflicts_with_pinned_roll(self):
        r=self._check(rotated=True)
        self.assertEqual(r["status"],"rejected")
        self.assertIn("including roll",r["reason"])

    def test_stale_png_cannot_inherit_other_source_receipt(self):
        r=self._check(stale=True)
        self.assertEqual(r["status"],"rejected")
        self.assertIn("Stale or altered artifact: alternate",r["reason"])

    def test_mismatched_sampling_is_not_artistic_evidence(self):
        r=self._check(samples=48)
        self.assertEqual(r["status"],"rejected")
        self.assertIn("sampling",r["reason"])


if __name__=="__main__":
    unittest.main()
