import copy
import json
import math
import unittest

from studio3d.assembly_evidence import inspect_mesh


def _synthetic():
    """A bounded witness-contract fixture, not a Blender or collision test."""
    spec = {
        "schema_version":1,"kind":"recessed_plate","units":"m",
        "body":{"id":"plate","length_m":.12,"width_m":.08,"height_m":.016},
        "wells":[{"id":"nest","depth_m":.005}],
        "insert":{"id":"removable","well_id":"nest","clearance_m":.001,"seated_top_m":.016},
        "cameras":{"hero_m":[.14,-.22,.072],"alternate_m":[0,0,.25],"aim_m":[0,0,.014],"lens_mm":50},
        "protection":["stage","window","camera_hero","camera_alternate"],
    }
    cameras = {}
    planned = {}
    for name in ("hero","alternate"):
        eye = spec["cameras"][name+"_m"]
        aim = spec["cameras"]["aim_m"]
        delta = [a-b for a,b in zip(aim,eye)]
        forward = [d/math.hypot(*delta) for d in delta]
        label = "camera_"+name
        cameras[label] = {"center_m":eye,"forward":forward,"lens_mm":50}
        planned[label] = {"position_m":eye,"aim_m":aim,"projection":"PERSP","lens_mm":50,
                          "matrix_world":[[0,0,-v,pos] for v,pos in zip(forward,eye)]+[[0,0,0,1]]}
    data = {
        "schema_version":1,"units":"m","coordinates":"right-handed Z-up","scale_length":1,
        "body":{"id":"plate","bounds_m":[[-.06,-.04,0],[.06,.04,.016]],"nonmanifold_edges":0,
                "support":{"plane_z_m":0,"contact_vertex_count":4,"footprint_span_m":[.10,.06],
                           "footprint_area_m2":.006,
                           "points_m":[[-.05,-.03,0],[.05,-.03,0],[.05,.03,0],[-.05,.03,0]]}},
        "wells":[{"id":"nest","measured_depth_m":.005,"floor_z_m":[.011,.011,.011],
                  "concave_turns":3,"depth_basis":"synthetic floor witness","contour_basis":"draft"}],
        "insert":{"id":"removable","well_id":"nest","bounds_m":[[-.01,-.015,.0112],[.01,.015,.016]],
                  "nonmanifold_edges":0,"seat_top_m":.016,"nominal_clearance_m":.001,
                  "profile_sample_clearance_m":.001,"vertical_floor_gap_m":.0002,
                  "mesh_overlap_pairs":0,"swept_overlap_pairs":0,"sweep_samples":3,
                  "sweep":[{"dz_m":dz,"triangle_overlap_pairs":0} for dz in (0,.002,.006)]},
        "controls":{"cameras":planned},
        "runtime_receipt":{"source_reopened":True,"source_sha256":"b"*64,"spec_sha256":"a"*64,
                           "hashes":{"spec":"a"*64,"source":"b"*64,"measurements":"c"*64,
                                     "hero":"d"*64,"alternate":"e"*64},
                           "reopen":{"cameras":cameras,"scene_objects":spec["protection"]},
                           "images":{"hero":{"dimensions_px":[256,192],"png_sha256":"d"*64},
                                     "alternate":{"dimensions_px":[256,192],"png_sha256":"e"*64}}}
    }
    return spec,data


class AssemblyEvidenceTest(unittest.TestCase):
    def test_complete_bounded_noop_does_not_change_inputs_or_approve(self):
        s,m=_synthetic()
        original=copy.deepcopy((s,m))
        result=inspect_mesh(s,m)
        self.assertEqual((s,m),original)
        self.assertEqual(result["status"],"pass")
        self.assertTrue(all(c["status"]=="pass" for c in result["checks"].values()))
        self.assertEqual(result["accepted_state"],"unchanged")
        self.assertEqual(result["visual_review"],"pending")
        json.dumps(result,allow_nan=False)

    def test_empty_witness_stays_partial(self):
        s,_=_synthetic()
        r=inspect_mesh(s,{})
        self.assertEqual(r["status"],"partial")
        self.assertTrue(all(c["status"]=="pending" for c in r["checks"].values()))

    def test_interfering_insert_fails_even_if_top_height_is_flush(self):
        s,m=_synthetic()
        # Compact test double for a deliberate interference at the seated pose.
        m["insert"]["mesh_overlap_pairs"]=7
        m["insert"]["swept_overlap_pairs"]=7
        m["insert"]["sweep"][0]["triangle_overlap_pairs"]=7
        r=inspect_mesh(s,m)
        self.assertEqual(r["status"],"failed")
        self.assertEqual(r["checks"]["flush_seat"]["status"],"pass")
        self.assertIn("overlap",r["checks"]["sampled_nest"]["reason"])
        self.assertEqual(r["accepted_state"],"unchanged")

    def test_changed_camera_aim_rejected_despite_same_position_and_lens(self):
        s,m=_synthetic()
        m["runtime_receipt"]["reopen"]["cameras"]["camera_hero"]["forward"]=[0,0,-1]
        r=inspect_mesh(s,m)
        self.assertEqual(r["checks"]["planned_camera_controls"]["status"],"pass")
        self.assertEqual(r["checks"]["reported_capture_binding"]["status"],"failed")

    def test_support_span_without_2d_hull_does_not_pass(self):
        s,m=_synthetic()
        del m["body"]["support"]["footprint_area_m2"]
        r=inspect_mesh(s,m)
        self.assertEqual(r["status"],"partial")
        self.assertEqual(r["checks"]["planar_support"]["status"],"pending")


if __name__=="__main__":
    unittest.main()
