from collections import Counter
import math
import unittest

from studio3d.assembly_geometry import body_mesh, concave_turns, insert_mesh, kidney_outline, well_mesh


class AssemblyGeometryTests(unittest.TestCase):
    def setUp(self):
        self.plate=dict(length_m=.171,width_m=.107,height_m=.0165,corner_m=.010)
        self.well=dict(id='kidney_recess',center_m=[.014,-.012],size_m=[.055,.031],
                       depth_m=.0068,indent=.21)
        self.insert=dict(id='porcelain_insert',well_id='kidney_recess',clearance_m=.0011,
                         seated_top_m=self.plate['height_m'])

    def _watertight(self,vertices,faces):
        edges=Counter(tuple(sorted((a,b))) for f in faces for a,b in zip(f,f[1:]+f[:1]))
        self.assertTrue(all(x==2 for x in edges.values()))
        self.assertTrue(all(len(set(f))==len(f) for f in faces))
        self.assertTrue(all(math.isfinite(n) for v in vertices for n in v))

    def test_kidney_outline_has_real_concave_turn_and_exact_metric_aabb(self):
        poly=kidney_outline(self.well['center_m'],self.well['size_m'],self.well['indent'])
        self.assertGreater(concave_turns(poly),0)
        for i in range(2):
            lo=min(v[i] for v in poly)
            hi=max(v[i] for v in poly)
            self.assertAlmostEqual(hi-lo,self.well['size_m'][i],places=12)
            self.assertAlmostEqual((hi+lo)/2,self.well['center_m'][i],places=12)

    def test_edited_dimensions_keep_a_closed_plate_and_flat_foot(self):
        p,faces=body_mesh(self.plate)
        self._watertight(p,faces)
        self.assertEqual(min(v[2] for v in p),0)
        self.assertEqual(max(v[2] for v in p),self.plate['height_m'])
        self.assertGreaterEqual(sum(v[2]==0 for v in p),4)
        self.assertAlmostEqual(max(v[0] for v in p)-min(v[0] for v in p),self.plate['length_m'])
        self.assertAlmostEqual(max(v[1] for v in p)-min(v[1] for v in p),self.plate['width_m'])

    def test_distinct_well_and_insert_are_closed_and_at_spec_seat(self):
        h=self.plate['height_m']
        cutter,faces=well_mesh(self.well,h)
        self._watertight(cutter,faces)
        self.assertAlmostEqual(min(v[2] for v in cutter),h-self.well['depth_m'])
        scoop,faces,receipts=insert_mesh(self.insert,self.well,h)
        self._watertight(scoop,faces)
        self.assertAlmostEqual(max(v[2] for v in scoop),self.insert['seated_top_m'])
        self.assertAlmostEqual(min(v[2] for v in scoop),h-self.well['depth_m']+.00022)
        self.assertAlmostEqual(receipts['profile_sample_clearance_m'],self.insert['clearance_m'])
        self.assertGreater(receipts['floor_thickness_m'],.001)

    def test_bad_metric_geometry_refused_not_coerced(self):
        with self.assertRaisesRegex(ValueError,'indentation'):
            kidney_outline([0,0],[.05,.03],.000001)
        changed=dict(self.insert,seated_top_m=.010)
        with self.assertRaisesRegex(ValueError,'Insufficient'):
            insert_mesh(changed,self.well,self.plate['height_m'])


if __name__=='__main__':
    unittest.main()
