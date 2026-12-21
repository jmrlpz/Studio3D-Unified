"""Authoring invariants across charts, asset types and native-compatible maps."""
import copy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from collections import Counter
import numpy as np
from studio3d.surface_chart import compile_surface, rasterize, run
from studio3d.formed_surround import formed_surround


EXAMPLE = Path(__file__).resolve().parents[1]/"examples"/"surface-chart"


class Charts(unittest.TestCase):
    def setUp(self):
        self.spec=json.loads((EXAMPLE/"cover.json").read_text(encoding="utf-8"))

    def test_map_semantics_and_locality(self):
        maps, counts=rasterize(self.spec)
        self.assertEqual(len(maps),3)
        self.assertTrue(all(n>400 for n in counts))
        for arr in maps.values():
            self.assertEqual(arr.shape,(512,512,3))
            self.assertEqual(arr.dtype,np.uint8)
        c=maps["basecolor-srgb.png"]
        o=maps["orm-linear.png"]
        n=maps["normal-opengl.png"]
        self.assertTrue((o[:,:,0]==255).all())
        # Protected bottom edge away from all specified zones.
        self.assertEqual(c[-1,0].tolist(),[61,87,74])
        self.assertEqual(o[-1,0].tolist(),[255,156,0])
        self.assertEqual(n[-1,0].tolist(),[128,128,255])
        def uv(x,y): return int(512*(1-y/.14)),int(512*x/.32)
        self.assertLess(int(o[uv(.145,.097)][1]),110)
        self.assertGreater(int(o[uv(.048,.125)][2]),130)
        self.assertGreater(int(o[uv(.275,.032)][1]),180)

    def test_determinism_and_new_seed_preserves_placement(self):
        a,_=rasterize(self.spec)
        b,_=rasterize(copy.deepcopy(self.spec))
        self.assertTrue(all(np.array_equal(a[k], b[k]) for k in a))
        self.spec["seed"]+=1
        b,_=rasterize(self.spec)
        self.assertFalse(np.array_equal(a["orm-linear.png"],b["orm-linear.png"]))
        self.assertTrue(np.array_equal(a["orm-linear.png"][-1,0],b["orm-linear.png"][-1,0]))

    def test_publish_derivative_only(self):
        with TemporaryDirectory() as d:
            out=Path(d)/"material"
            req=EXAMPLE/"masonry.json"
            src=req.read_bytes()
            self.assertEqual(run(req,out,dry_run=True)["status"],"planned")
            self.assertFalse(out.exists())
            self.assertEqual(run(req,out)["status"],"built")
            self.assertEqual(req.read_bytes(),src)
            self.assertEqual(len(list(out.iterdir())),5)
            with self.assertRaisesRegex(ValueError,"new local directory"):
                run(req,out)

    def test_refuses_tiny_and_hidden_fields(self):
        self.spec["zones"][0]["radii_m"][0]=.0006
        with self.assertRaisesRegex(ValueError,"texels"):
            compile_surface(self.spec)
        self.spec["external_map"]="bad.png"
        with self.assertRaisesRegex(ValueError,"Expected fields"):
            compile_surface(self.spec)


class Surrounds(unittest.TestCase):
    profile=[(0,.07,.08,5,.045,.045,2),(.01,.075,.085,5,.043,.043,2),
             (.03,.065,.065,3,.040,.040,2),(.04,.06,.06,2,.04,.04,2)]

    def test_closed_solid_with_open_bore(self):
        v,f,role=formed_surround(self.profile,segments=64)
        edge=Counter(tuple(sorted((a,b))) for face in f
                     for a,b in zip(face,face[1:]+face[:1]))
        # Manifold and genus 1, so the center cannot be a capped disk.
        self.assertEqual(set(edge.values()),{2})
        self.assertEqual(len(v)-len(edge)+len(f),0)
        self.assertGreater(min(np.hypot(x,y) for x,y,_ in v),.039)
        self.assertEqual(set(role),{"inside","outside","top","bottom"})
        directed=Counter((a,b) for face in f for a,b in zip(face,face[1:]+face[:1]))
        self.assertTrue(all(directed[a,b]==directed[b,a]==1 for a,b in edge))

    def test_refuses_crossing_inner_section(self):
        with self.assertRaisesRegex(ValueError,"nested half extents"):
            formed_surround(self.profile+[(.05,.05,.05,2,.051,.02,2)])
