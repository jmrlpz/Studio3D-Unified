from collections import Counter
import unittest

from studio3d.assembly_geometry import exterior_samples, insert_mesh, plan_pinchtab


class MetricPinchTabTests(unittest.TestCase):
    def setUp(self):
        self.h=.018
        self.well=dict(id='alternate_socket',center_m=[-.024,.019],size_m=[.063,.034],
                       depth_m=.0072,indent=.19)
        self.part=dict(id='other_insert',well_id='alternate_socket',clearance_m=.0011,seated_top_m=self.h)

    def test_second_compatible_insert_keeps_exact_existing_base(self):
        baseline=insert_mesh(self.part,self.well,self.h)
        points,faces,root,rec=plan_pinchtab(self.part,self.well,self.h)
        self.assertEqual(baseline,insert_mesh(self.part,self.well,self.h))
        self.assertEqual(rec['target_id'], 'other_insert')
        self.assertEqual(rec['union'],'EXACT')
        self.assertGreaterEqual(rec['headroom_m'],.0005)
        self.assertAlmostEqual(rec['top_z_m']+rec['headroom_m'],self.h)
        self.assertGreaterEqual(rec['height_above_inner_floor_m'],.0025)
        self.assertGreater(rec['accessible_face_height_m'],0)
        self.assertTrue(rec['artificial_pad_proxy']['checked'])
        self.assertGreater(rec['artificial_pad_proxy']['clearance_m'],0)
        self.assertLess(rec['bounds_m'][0][2],rec['inner_floor_z_m'])
        edges=Counter(tuple(sorted((a,b))) for f in faces for a,b in zip(f,f[1:]+f[:1]))
        self.assertTrue(all(c==2 for c in edges.values()))
        self.assertGreater(len(exterior_samples(*baseline[:2])),len(points))
        self.assertEqual(len(root),len(faces[0]))

    def test_shallow_sleeve_refuses_instead_of_raising_tip(self):
        with self.assertRaisesRegex(ValueError,'too shallow'):
            plan_pinchtab(self.part,dict(self.well,depth_m=.0035),self.h)

    def test_limited_approach_space_is_not_granted(self):
        with self.assertRaisesRegex(ValueError,'too narrow|insufficient physical clearance'):
            plan_pinchtab(self.part,dict(self.well,size_m=[.063,.019]),self.h)


if __name__=='__main__':
    unittest.main()
