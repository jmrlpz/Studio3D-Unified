import copy
import tempfile
import unittest
from pathlib import Path

from studio3d.adaptive_craft import build, measure_contact
from studio3d.base import stamp, write
from studio3d.workshop import prepare


class AdaptiveCraftTests(unittest.TestCase):
    def setUp(self):
        self.plan = {'route': {'kind': 'bench_stand'}}
        self.result = build(self.plan)
        self.scene = self.result['scene']

    def test_scene_reopens_and_contact_defect_is_measured(self):
        self.assertEqual(self.result['status'], 'built')
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / 'scene.json'
            write(path, self.scene)
            self.assertEqual(prepare(path), self.scene)
        measurement, = self.result['observations']
        self.assertEqual(measurement['status'], 'measured')
        self.assertEqual(measurement['evaluated_scene_sha256'], stamp(self.scene))
        self.assertEqual(measurement['coverage'], 'complete')
        self.assertAlmostEqual(measurement['min_gap_m'], .003)
        self.assertAlmostEqual(measurement['max_gap_m'], .003)
        self.assertAlmostEqual(measurement['footprint_m2'], .000252)
        self.assertFalse(measurement['contact_pass'])
        self.assertEqual(self.scene['protect'], ['base', 'stage'])
        self.assertEqual(self.scene['objects'][1]['size_m'], [.120, .070, .016])

    def test_no_mutation_or_shared_geometry(self):
        candidate = build(self.plan)['scene']
        candidate['objects'][2]['center_m'][2] -= .003
        after = measure_contact(candidate)
        self.assertTrue(after['contact_pass'])
        self.assertNotEqual(after['evaluated_scene_sha256'], stamp(self.scene))
        self.assertTrue(measure_contact(self.scene)['abs_residual_m'] > .002)

    def test_plane_contact_without_full_support_fails(self):
        candidate = copy.deepcopy(self.scene)
        candidate['objects'][2]['center_m'] = [.060, 0, .061]
        after = measure_contact(candidate)
        self.assertEqual(after['status'], 'measured')
        self.assertEqual(after['coverage'], 'incomplete')
        self.assertAlmostEqual(after['abs_residual_m'], 0)
        self.assertGreater(after['missing_m2'], 0)
        self.assertFalse(after['contact_pass'])

    def test_rotation_cannot_pass_planar_probe(self):
        self.scene['objects'][2]['rotation_deg'][1] = 12
        m = measure_contact(self.scene)
        self.assertEqual(m['status'], 'unsupported')
        self.assertIsNone(m['contact_pass'])

    def test_no_geometry_for_native_or_unknown_routes(self):
        for route in ('native', 'glass_cathedral', None):
            result = build({'route': {'kind': route}})
            self.assertEqual(result['status'], 'not_supported')
            self.assertIsNone(result['scene'])
            self.assertEqual(result['observations'], [])


if __name__ == '__main__':
    unittest.main()
