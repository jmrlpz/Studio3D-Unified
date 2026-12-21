"""Pure geometry-gate checks, intentionally not native renderer fixtures."""
from copy import deepcopy
import unittest

from studio3d.assembly_scoop_evidence import _geometry_pair, _reopened_scope


def _geometry():
    spec={"insert":{"id":"scoop"}}
    common={
        "body":{"geometry_sha256":"1"*64},"wells":[{"id":"nest"}],
        "controls":{"window":{"watts":15}},"look":{"material":"unchanged"},
        "insert":{"id":"scoop","feature":None,"original_geometry_sha256":"2"*64,
                  "bounds_m":[[0,-.04,.01122],[.060,-.01,.018]],"seat_top_m":.018,
                  "exterior":{"sample_sha256":"3"*64,"sample_count":1656,"max_distance_m":1e-8,"method":"snap"},
                  "components":1,"nonmanifold_edges":0,"open_edges":0,"degenerate_faces":0,
                  "sweep_samples":13,"mesh_overlap_pairs":0,"swept_overlap_pairs":0,
                  "sweep":[{"dz_m":i*.0007,"triangle_overlap_pairs":0} for i in range(13)],
                  "nominal_clearance_m":.0012,"profile_sample_clearance_m":.0012,
                  "vertical_floor_gap_m":.00022},
    }
    changed=deepcopy(common)
    changed["insert"]["feature"]={
        "id":"scoop_pinchtab","target_id":"scoop","union":"EXACT",
        "bounds_m":[[.02858,-.0275,.01192],[.04518,-.0225,.01582]],
        "length_m":.015,"pinch_width_m":.004,"height_above_inner_floor_m":.0034,
        "inner_floor_z_m":.01242,"top_z_m":.01582,"headroom_m":.00218,
        "accessible_face_height_m":.002,"short_axis_clearance_m":[.0074,.0092],
        "evaluated_top_z_m":.01582,"evaluated_headroom_m":.00218,"evaluated_sample_vertices":144,
        "operand":{"name":"scoop__pinch_profile","linked_to":"scoop","hidden_render":True,
                   "hidden_viewport":True,"operation":"UNION","solver":"EXACT"}
    }
    return common,changed,spec


def _reopened():
    a={"spec":{"body":{"id":"tray"},"insert":{"id":"scoop"}}, "r":{"reopen":{
        "meshes":{"tray":{"evaluated_geometry_sha256":"1"*64},
                  "scoop":{"evaluated_geometry_sha256":"2"*64,"evaluated_connected_components":1,
                           "evaluated_nonmanifold_edges":0,"evaluated_open_edges":0,
                           "evaluated_degenerate_faces":0,"evaluated_bounds_m":[[0,0,0],[1,1,1]],
                           "modifiers":[]}},
        "scene_objects":["scoop","tray"],"ambient":{"strength":.2},
    }}}
    b=deepcopy(a)
    y=b["r"]["reopen"]
    y["scene_objects"].append("scoop__pinch_profile")
    y["meshes"]["scoop__pinch_profile"]={"hide_render":True,"hidden_in_layer":True}
    y["meshes"]["scoop"].update(evaluated_geometry_sha256="3"*64,
        modifiers=[{"type":"BOOLEAN","operation":"UNION","solver":"EXACT","operand":"scoop__pinch_profile",
                    "show_render":True,"show_viewport":True}])
    return a,b


class ScoopOnlyEvidenceTest(unittest.TestCase):
    def test_candidate_fit_and_tip_do_not_change_original_witness(self):
        a,b,spec=_geometry()
        before=deepcopy((a,b))
        r=_geometry_pair(a,b,spec)
        self.assertAlmostEqual(r["feature"]["headroom_m"],.00218)
        self.assertAlmostEqual(r["fit"]["candidate_profile_clearance_m"],.0012)
        self.assertEqual(r["fit"]["sampled_lift_poses"],13)
        self.assertIn("not a human",r["feature"]["scope"])
        self.assertEqual((a,b),before)

    def test_changed_tray_rejected_with_identical_material_lighting_and_cameras(self):
        a,b,spec=_geometry()
        b["body"]["geometry_sha256"]="a"*64
        with self.assertRaisesRegex(ValueError,"Protected assembly body changed"):
            _geometry_pair(a,b,spec)

    def test_evaluated_tip_protrusion_rejected_even_with_good_plan_and_bounds(self):
        a,b,spec=_geometry()
        b["insert"]["feature"]["evaluated_top_z_m"]=.0181
        b["insert"]["feature"]["evaluated_headroom_m"]=-.0001
        with self.assertRaisesRegex(ValueError,"Evaluated tab tip"):
            _geometry_pair(a,b,spec)

    def test_sampled_clearance_regression_rejected_despite_zero_overlaps(self):
        a,b,spec=_geometry()
        b["insert"]["profile_sample_clearance_m"]-=.00005
        with self.assertRaisesRegex(ValueError,"worse sampled"):
            _geometry_pair(a,b,spec)

    def test_hidden_operand_is_scoped_but_not_a_loose_visible_source(self):
        a,b=_reopened()
        self.assertEqual(_reopened_scope(a,b)["evaluated_connected_components"],1)
        b["r"]["reopen"]["meshes"]["scoop__pinch_profile"]["hide_render"]=False
        with self.assertRaisesRegex(ValueError,"visible"):
            _reopened_scope(a,b)

    def test_unchanged_tray_snapshot_required_independent_of_build_receipt(self):
        a,b=_reopened()
        b["r"]["reopen"]["meshes"]["tray"]["evaluated_geometry_sha256"]="d"*64
        with self.assertRaisesRegex(ValueError,"reopened tray geometry"):
            _reopened_scope(a,b)


if __name__ == "__main__":
    unittest.main()
