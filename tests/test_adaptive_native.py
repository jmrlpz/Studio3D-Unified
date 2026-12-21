import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from studio3d.adaptive_craft import build
from studio3d.adaptive_native import build_native
from studio3d.base import digest, read, write


class AdaptiveNativeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        self.scene = root / 'scene.json'
        self.out = root / 'native'
        self.out.mkdir()
        self.source = build({'route': {'kind': 'bench_stand'}})['scene']
        write(self.scene,self.source)

    def test_no_overwrite_when_stage_nonempty(self):
        protected = self.out / 'workshop.blend'
        protected.write_bytes(b'owned data')
        outcome = build_native(self.scene,self.out)
        self.assertEqual(outcome['status'],'failed')
        self.assertEqual(protected.read_bytes(),b'owned data')
        self.assertEqual(outcome['artifacts'],{})

    def test_unsupported_geometry_does_not_advertise_native_artifacts(self):
        self.source['objects'][2]['shape']='sphere'
        write(self.scene,self.source)
        outcome = build_native(self.scene,self.out)
        self.assertEqual(outcome['status'],'failed')
        self.assertIsNone(outcome['observed_backend'])
        self.assertIn('axis-aligned',outcome['reason'])
        self.assertEqual(list(self.out.iterdir()),[])

    def test_missing_blender_is_explicit(self):
        missing=str(self.out/'no-such-blender')
        sha=digest(self.scene)
        with patch.dict(os.environ, STUDIO3D_BLENDER=missing):
            result=build_native(self.scene,self.out)
        self.assertEqual(result['status'],'unavailable')
        self.assertIsNone(result['observed_backend'])
        self.assertEqual(result['artifacts'],{})
        self.assertEqual(digest(self.scene),sha)

    def test_finish_denies_unmatched_unallowlisted_and_protected_targets(self):
        recipe=dict(kind='brushed_metal',asset_id='upright',axis='z',spacing_m=.0002)
        invalid=[
            (False,recipe,'matched'),
            (True,recipe|dict(asset_id='base'),'protected'),
            (True,recipe|dict(asset_id='absent'),'conductor'),
            (True,recipe|dict(axis='world'),'axis'),
            (True,recipe|dict(spacing_m=.002),'spacing'),
            (True,recipe|dict(spacing_m=True),'spacing'),
            (True,recipe|dict(path='shader.py'),'allowlisted'),
        ]
        sha=digest(self.scene)
        for compare,request,why in invalid:
            with self.subTest(request=request,comparison=compare):
                result=build_native(self.scene,self.out,comparison=compare,finish=request)
                self.assertEqual(result['status'],'failed')
                self.assertIn(why,result['reason'])
                self.assertEqual(result['artifacts'],{})
                self.assertEqual(list(self.out.iterdir()),[])
        self.assertEqual(digest(self.scene),sha)

    @unittest.skipUnless(os.getenv('STUDIO3D_TEST_ADAPTIVE_NATIVE')=='1','Set STUDIO3D_TEST_ADAPTIVE_NATIVE=1 for actual Blender and Node smoke')
    def test_native_capture_is_reopened_and_gltf_validated(self):
        sha=digest(self.scene)
        result=build_native(self.scene,self.out)
        self.assertEqual(result['status'],'rendered',result)
        self.assertEqual(result['observed_backend'],'blender-cycles-cpu')
        self.assertEqual(digest(self.scene),sha)
        receipt=read(self.out/result['artifacts']['receipt'])
        self.assertEqual(receipt['scene_sha256'],sha)
        self.assertEqual(receipt['native']['device'],'CPU')
        self.assertEqual(receipt['artistic_review'],'pending')
        self.assertEqual(receipt['native']['coordinates'],'right-handed Z-up')
        self.assertEqual(receipt['glb']['coordinates'],'right-handed Y-up')
        self.assertEqual(receipt['glb']['errors'],0)
        for key in ('hero','alternate'):
            self.assertEqual(receipt['images'][key]['width'],256)
            self.assertEqual(receipt['images'][key]['height'],192)
        for role in ('source','glb','hero','alternate'):
            rel=result['artifacts'][role]
            self.assertEqual(digest(self.out/rel),receipt['hashes'][rel])
        contact,=receipt['native']['contacts']
        self.assertEqual(contact['coverage'],'complete')
        self.assertAlmostEqual(contact['min_gap_m'],.003,places=7)
        self.assertAlmostEqual(contact['max_gap_m'],.003,places=7)
        self.assertFalse(contact['contact_pass'])
