"""Pure protocol and negative tests. No renderer, user hand or true authoring."""
from copy import deepcopy
import unittest

from studio3d.assembly_access_evidence import inspect_access_trace
from studio3d.base import stamp


def _fixtures():
    center=[.03688,-.025]
    face=.01412
    start=.01905
    run=start-face
    desc=[]
    for i in range(21):
        z=start-run*i/20
        desc.append({"index":i,"phase":"descent","path_distance_m":run*i/20,
                     "left_center_m":[center[0],center[1]-.0077,z],
                     "right_center_m":[center[0],center[1]+.0077,z]})
    for i in range(1,5):
        d=i*.00025
        off=.0077-d
        desc.append({"index":20+i,"phase":"closing","path_distance_m":run+d,
                     "left_center_m":[center[0],center[1]-off,face],
                     "right_center_m":[center[0],center[1]+off,face]})
    policy={"minimum_clearance_m":.000125,"final_hover_m":.0002,"outward_offset_m":.0077,
            "final_offset_m":.0067,"max_step_m":.00025,"start_above_rim_m":.00025}
    locked={"policy_id":"scoop_access_jaws_v1","major_axis":"x","pinch_axis":"y",
            "pad":{"size_m":[.006,.009,.0016],"span_across_m":.009,"span_along_m":.006,"height_m":.0016,
                   "xy_corner_radius_m":.00065},"section_preflight":{"inner_floor_z_m":.01242},
            "relief_limits":{"min_cut_z_m":.01352},"saddle_center_m":center,"face_center_z_m":face,
            "rim_z_m":.018,"policy":policy,"samples":desc}
    locked["policy_sha256"]=stamp(locked)
    rows=[]
    for fixed in desc:
        stats={obj:{"surface_pairs":0,"containment_hits":0,"guard_surface_pairs":0}
               for obj in ("tray","scoop","paired_gauges")}
        rows.append({"index":fixed["index"],"phase":fixed["phase"],"travel_m":fixed["path_distance_m"],
                     "centers_m":[fixed["left_center_m"].copy(),fixed["right_center_m"].copy()],
                     "pairs":stats,"clearance_m":.0002,"pass_proxy":True})
    trace={"schema_version":1,"plan_sha256":locked["policy_sha256"],"policy":deepcopy(policy),
           "proxy_extent_m":[.009,.006,.0016],"samples":rows,
           "first_block":None,"containment_method":"synthetic bidirectional recorded witnesses",
           "retreat_sample_indices":list(range(24,-1,-1))}
    return trace,locked


class AccessEvidenceTest(unittest.TestCase):
    def test_distinguish_guard_from_physical_and_below_permitted_stock(self):
        t,l=_fixtures()
        rows=t["samples"]
        rows[1]["pairs"]["scoop"]["guard_surface_pairs"]=14
        rows[1]["pass_proxy"]=False
        rows[2]["pairs"]["scoop"]["surface_pairs"]=4
        rows[2]["pass_proxy"]=False
        rows[20]["pairs"]["scoop"]["surface_pairs"]=5
        rows[20]["pass_proxy"]=False
        rows[20]["witnesses"]=[{"owner":"scoop","side":"left","collision_kind":"surface_bvh",
                               "overlapping_gauge_triangle_z_m":[.01332,.01332]}]
        t["first_block"]={"index":1,"phase":"descent","travel_m":rows[1]["travel_m"],
                          "owner":"scoop","has_triangle_overlap":False,"region":"sampled_guard_band"}
        outcome=inspect_access_trace(t,l)
        self.assertEqual(outcome["status"],"blocked")
        self.assertEqual(outcome["first_block"]["event_kind"],"guard_only")
        self.assertEqual(outcome["metrics"]["first_physical_block"]["index"],2)
        self.assertEqual(outcome["decisive_below_cut_witness"]["index"],20)
        self.assertEqual(outcome["cut_disposition"],"prohibited_below_permissible_floor")
        self.assertFalse(outcome["candidate_authorized"])

    def test_moving_path_cannot_skip_across_an_unsampled_interval(self):
        t,l=_fixtures()
        del t["samples"][11]
        outcome=inspect_access_trace(t,l)
        self.assertEqual(outcome["status"],"rejected")
        self.assertIn("exact locked pose",outcome["reason"])

    def test_clear_samples_are_neither_human_fit_nor_geometry_authorization(self):
        t,l=_fixtures()
        outcome=inspect_access_trace(t,l)
        self.assertEqual(outcome["status"],"clear_sampled")
        self.assertEqual(outcome["accepted_state"],"unchanged")
        self.assertFalse(outcome["candidate_authorized"])
        self.assertTrue(any("unsampled" in x for x in outcome["limitations"]))

    def test_surface_only_clear_is_not_clear_without_containment_witness(self):
        t,l=_fixtures()
        t["samples"][8]["pairs"]["tray"]["containment_hits"]=None
        r=inspect_access_trace(t,l)
        self.assertEqual(r["status"],"inconclusive")
        self.assertFalse(r["metrics"]["sampled_containment_complete"])

    def test_receipt_cannot_forge_earlier_collision(self):
        t,l=_fixtures()
        t["samples"][4]["pairs"]["scoop"]["surface_pairs"]=1
        t["samples"][4]["pass_proxy"]=False
        t["first_block"]={"index":1,"phase":"descent","travel_m":t["samples"][1]["travel_m"],
                          "owner":"scoop","has_triangle_overlap":True}
        r=inspect_access_trace(t,l)
        self.assertEqual(r["status"],"rejected")
        self.assertIn("first block",r["reason"])


if __name__=="__main__":
    unittest.main()
