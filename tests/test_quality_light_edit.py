import unittest

from studio3d.quality_light_edit import bounded,scope


class TestLightAuthority(unittest.TestCase):
    def test_bounds_reject_non_numbers_and_outliers(self):
        for v in (True,'1',float('nan'),float('inf'),-.25,999):
            with self.subTest(v=v), self.assertRaisesRegex(ValueError,'outside'):
                bounded(v,.3,18)
        self.assertEqual(bounded(15,.3,18),15.)

    def test_remote_and_parent_paths_refused_without_native_launch(self):
        # No filesystem operation is attempted on these two untrusted path shapes.
        for p in ('https://invalid.example/test.blend','../outside.blend'):
            with self.subTest(p=p), self.assertRaisesRegex(ValueError,'ordinary local path'):
                scope(p,'Unused','Named fill',.3,18)
