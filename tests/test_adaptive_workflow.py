"""Public adaptive CLI acceptance; default run proves contracts, not hardware quality."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

from studio3d.base import ROOT
from studio3d.contracts import validate

BENCH = (
    "Make a bench inspection stand for a small clockmaker’s workshop. "
    "Keep its brushed brass upright fixed to a dark timber base; show the joint "
    "clearly in an interactive tabletop review."
)
UNSUPPORTED = (
    "Build a sculpted six-legged ceramic lantern with a hollow interior and "
    "perforated fins under warm museum lights."
)


def invoke(*args):
    return subprocess.run(
        [sys.executable, '-B', '-m', 'studio3d', *map(str, args)],
        cwd=ROOT, capture_output=True, text=True, timeout=40,
    )


class AdaptiveWorkflow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        help_ = invoke('--help')
        if help_.returncode:
            raise RuntimeError(f"Studio3D help failed: {help_.stderr}")
        if re.search(r'^\s+adaptive\s', help_.stdout, re.MULTILINE) is None:
            if os.environ.get('STUDIO3D_REQUIRE_ADAPTIVE') == '1':
                raise AssertionError('Adaptive CLI is not registered in a required integrated run.')
            raise unittest.SkipTest('Adaptive CLI not registered in this worktree; run in merged candidate.')

    def fixture(self, brief=BENCH):
        directory = tempfile.TemporaryDirectory(prefix='studio3d-adaptive-test-')
        self.addCleanup(directory.cleanup)
        root = Path(directory.name).resolve()
        source = root/'brief.txt'
        source.write_text(brief + '\n', encoding='utf-8')
        return source, root/'output'

    def run_adaptive(self, source, out, *args):
        return invoke('adaptive', '--brief', source, '--out', out, '--json', *args)

    def receipt(self, source, out, *args):
        original = source.read_bytes()
        run = self.run_adaptive(source, out, *args)
        self.assertEqual(run.returncode, 0, (run.stdout, run.stderr))
        summary = json.loads(run.stdout)
        self.assertIsInstance(summary, dict, 'stdout must be one JSON result')
        self.assertEqual(source.read_bytes(), original)
        manifest = json.loads((out/'manifest.json').read_text(encoding='utf-8'))
        self.assertEqual(summary['status'], manifest['status'])
        self.assertEqual(manifest['schema_version'], 1)
        self.assertEqual(manifest['accepted_state'], 'unchanged')
        return manifest

    def safe_artifact(self, scope, name):
        self.assertIsInstance(name, str)
        path = Path(name)
        self.assertFalse(path.is_absolute() or '..' in path.parts or '\\' in name or ':' in name, name)
        anchored = scope/path
        self.assertTrue(anchored.resolve().is_relative_to(scope.resolve()), name)
        self.assertTrue(anchored.is_file(), name)
        self.assertGreater(anchored.stat().st_size, 0, name)
        return anchored

    def test_bench_manifest_has_measured_not_adopted_correction(self):
        source, out = self.fixture()
        manifest = self.receipt(source, out)
        self.assertEqual(manifest['status'], 'completed')
        plan = manifest['plan']
        self.assertEqual(
            set(plan['brief']), {'intent', 'physical_world', 'constraints', 'verification'},
        )
        self.assertEqual(plan['route']['kind'], 'bench_stand')
        self.assertEqual(plan['route']['requested_engine'], 'auto')
        self.assertTrue(plan['route']['reason'])
        self.assertEqual(set(plan['capabilities']), {'video', 'image', 'coding', 'spatial', 'context'})
        for row in plan['capabilities'].values():
            self.assertEqual(row['status'], 'unknown')
            self.assertTrue(row['reason'])
        scene_ref = manifest['scene']
        self.assertEqual(scene_ref['path'], 'scene.json')
        path = self.safe_artifact(out, scene_ref['path'])
        self.assertEqual(scene_ref['sha256'], hashlib.sha256(path.read_bytes()).hexdigest())
        scene = validate('Scene', json.loads(path.read_text(encoding='utf-8')))
        self.assertEqual(scene['units'], 'm')
        self.assertNotEqual(scene['eye_m'], scene['alternate_m'])
        objects = {row['id']: row for row in scene['objects']}
        base, upright = objects['base'], objects['upright']
        self.assertEqual(base['size_m'], [.12, .07, .016])
        self.assertTrue({'base', 'stage'} <= set(scene['protect']))
        self.assertNotIn('upright', scene['protect'])
        bottom = upright['center_m'][2] - .5 * upright['size_m'][2]
        top = base['center_m'][2] + .5 * base['size_m'][2]
        gap = bottom - top
        self.assertAlmostEqual(gap, .003)
        correction = manifest['correction']
        self.assertEqual(correction['status'], 'proposed')
        self.assertTrue(correction['reason'])
        proposal = correction['proposal']
        self.assertEqual(proposal['operation'], 'translate')
        self.assertEqual(proposal['asset_id'], 'upright')
        self.assertEqual(proposal['delta_m'][:2], [0, 0])
        self.assertAlmostEqual(proposal['delta_m'][2], -gap)
        for axis in (0, 1):
            foot_half = upright['size_m'][axis] / 2
            support_half = base['size_m'][axis] / 2
            self.assertLessEqual(abs(upright['center_m'][axis] - base['center_m'][axis]) + foot_half,
                                 support_half)
        preview = manifest['preview']
        self.assertIn(preview['status'], {'rendered', 'diagnostic', 'unavailable'})
        self.assertEqual(preview['requested_engine'], 'auto')
        self.assertTrue(preview['reason'])
        for name in preview['artifacts'].values():
            self.safe_artifact(out/'preview', name)
        if preview['status'] == 'rendered':
            self.assertTrue(preview['observed_backend'])
            self.assertIn('hero', preview['artifacts'])
        elif preview['status'] == 'unavailable':
            self.assertIsNone(preview['observed_backend'])
        evidence = manifest['evidence']
        self.assertIn(evidence['status'], {'observed', 'direct', 'unsupported', 'unavailable', 'skipped'})
        self.assertTrue(evidence['reason'])
        if evidence['status'] == 'skipped':
            self.assertFalse(evidence.get('artifacts'))
        else:
            self.assertIsInstance(evidence['observations'], list)
        for name in evidence.get('artifacts', {}).values():
            self.safe_artifact(out/'evidence', name)

    def test_unfamiliar_brief_returns_only_a_native_plan(self):
        source, out = self.fixture(UNSUPPORTED)
        manifest = self.receipt(source, out)
        self.assertEqual(manifest['status'], 'planning_only')
        self.assertEqual(manifest['plan']['route']['kind'], 'native')
        self.assertIsNone(manifest['scene'])
        self.assertIsNone(manifest['correction']['proposal'])
        self.assertEqual(manifest['preview']['status'], 'skipped')
        self.assertTrue(manifest['preview']['reason'])
        self.assertFalse((out/'scene.json').exists())

    def test_dry_run_and_existing_output_do_not_write(self):
        source, out = self.fixture()
        original = source.read_bytes()
        dry = self.run_adaptive(source, out, '--dry-run', '--engine', 'blender')
        self.assertEqual(dry.returncode, 0, (dry.stdout, dry.stderr))
        dry_record = json.loads(dry.stdout)
        self.assertTrue(dry_record['dry_run'])
        self.assertEqual(dry_record['writes'], 0)
        self.assertEqual(dry_record['plan']['route']['requested_engine'], 'blender')
        self.assertFalse(out.exists())
        out.mkdir()
        existing = out/'keep.txt'
        existing.write_text('protected', encoding='utf-8')
        refused = self.run_adaptive(source, out)
        self.assertNotEqual(refused.returncode, 0)
        self.assertEqual(existing.read_text(encoding='utf-8'), 'protected')
        self.assertEqual(list(out.iterdir()), [existing])
        self.assertEqual(source.read_bytes(), original)

    def test_hardware_readback_requires_known_adapter(self):
        expected = os.environ.get('STUDIO3D_ADAPTIVE_EXPECT_HARDWARE_BACKEND')
        if not expected:
            self.skipTest('No named/independently provisioned hardware renderer; CPU/diagnostic allowed.')
        source, out = self.fixture()
        preview = self.receipt(source, out)['preview']
        self.assertEqual(preview['status'], 'rendered')
        self.assertEqual(preview['observed_backend'], expected)
        self.assertNotRegex(expected.lower(), 'software|swiftshader|llvmpipe|diagnostic')
        self.safe_artifact(out/'preview', preview['artifacts']['hero'])
