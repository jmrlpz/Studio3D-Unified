"""Public adaptive CLI acceptance; default run proves contracts, not hardware quality."""
from copy import deepcopy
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


def invoke(*args, timeout=40, env=None):
    return subprocess.run(
        [sys.executable, '-B', '-m', 'studio3d', *map(str, args)],
        cwd=ROOT, capture_output=True, text=True, timeout=timeout, env=env,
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

    def run_adaptive(self, source, out, *args, timeout=40, env=None):
        return invoke('adaptive', '--brief', source, '--out', out, '--json', *args, timeout=timeout, env=env)

    def receipt(self, source, out, *args, timeout=40, env=None):
        original = source.read_bytes()
        run = self.run_adaptive(source, out, *args, timeout=timeout, env=env)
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
        manifest = self.receipt(source, out, '--engine', 'three')
        self.assertEqual(manifest['status'], 'completed')
        plan = manifest['plan']
        self.assertEqual(
            set(plan['brief']), {'intent', 'physical_world', 'constraints', 'verification'},
        )
        self.assertEqual(plan['route']['kind'], 'bench_stand')
        self.assertEqual(plan['route']['requested_engine'], 'three')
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
        self.assertEqual(preview['requested_engine'], 'three')
        self.assertTrue(preview['reason'])
        for name in preview['artifacts'].values():
            self.safe_artifact(out/'preview', name)
        if preview['status'] == 'rendered':
            self.assertTrue(preview['observed_backend'])
            self.assertIn('hero', preview['artifacts'])
        elif preview['status'] == 'unavailable':
            self.assertIsNone(preview['observed_backend'])
        if os.environ.get('STUDIO3D_ADAPTIVE_REQUIRE_WEBGL2') == '1':
            self.assertEqual(preview['status'], 'rendered', preview['reason'])
            self.assertEqual(preview['observed_backend'], 'three-webgl2')
            proof = json.loads(self.safe_artifact(out/'preview', preview['artifacts']['receipt']).read_text(encoding='utf-8'))
            self.assertTrue(all(n >= 4 for n in proof['browser']['readback'].values()))
            self.assertEqual(set(proof['browser']['readback']), {'hero', 'alternate'})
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

    def require_scoped(self):
        result = invoke('adaptive', '--help')
        self.assertEqual(result.returncode, 0, result.stderr)
        if '--apply-scoped' not in result.stdout:
            if os.environ.get('STUDIO3D_REQUIRE_SCOPED') == '1':
                self.fail('Scoped candidate flag is missing in the required integrated run.')
            self.skipTest('Scoped candidate flag not yet registered in this worktree.')

    def audit_sibling(self, out, manifest):
        # Original path and digest are the rollback authority; independent of any preview.
        origin = self.safe_artifact(out, manifest['scene']['path'])
        origin_hash = hashlib.sha256(origin.read_bytes()).hexdigest()
        self.assertEqual(origin_hash, manifest['scene']['sha256'])
        self.assertEqual(manifest['accepted_state'], 'unchanged')
        candidate = manifest['candidate']
        self.assertEqual(candidate['status'], 'candidate')
        self.assertEqual(candidate['artifact_root'], 'candidate')
        corrected = self.safe_artifact(out/'candidate', candidate['artifacts']['scene'])
        candidate_hash = hashlib.sha256(corrected.read_bytes()).hexdigest()
        self.assertEqual(candidate_hash, candidate['scene_sha256'])
        self.assertNotEqual(origin_hash, candidate_hash)
        before = validate('Scene', json.loads(origin.read_text(encoding='utf-8')))
        after = validate('Scene', json.loads(corrected.read_text(encoding='utf-8')))
        expected = deepcopy(before)
        expected_upright = next(obj for obj in expected['objects'] if obj['id'] == 'upright')
        actual_upright = next(obj for obj in after['objects'] if obj['id'] == 'upright')
        move = actual_upright['center_m'][2] - expected_upright['center_m'][2]
        self.assertAlmostEqual(move, manifest['correction']['proposal']['delta_m'][2], places=9)
        expected_upright['center_m'][2] = actual_upright['center_m'][2]
        self.assertEqual(after, expected, 'Only the approved upright Z may change')
        base = next(obj for obj in after['objects'] if obj['id'] == 'base')
        residual = actual_upright['center_m'][2] - actual_upright['size_m'][2] / 2 - (
            base['center_m'][2] + base['size_m'][2] / 2)
        self.assertLessEqual(abs(residual), .0002)
        for axis in (0, 1):
            self.assertLessEqual(
                abs(actual_upright['center_m'][axis] - base['center_m'][axis]) +
                actual_upright['size_m'][axis] / 2, base['size_m'][axis] / 2,
            )
        for name in candidate['artifacts'].values():
            self.safe_artifact(out/'candidate', name)
        receipt = json.loads(self.safe_artifact(
            out/'candidate', candidate['artifacts']['receipt']).read_text(encoding='utf-8'))
        self.assertEqual(receipt['source_sha256'], origin_hash)
        self.assertEqual(receipt['candidate_sha256'], candidate_hash)
        self.assertEqual(receipt['accepted_state'], 'unchanged')
        self.assertEqual(receipt['artistic_review'], 'pending')
        self.assertTrue(receipt['source_reopened'])
        self.assertEqual(hashlib.sha256(origin.read_bytes()).hexdigest(), origin_hash)

    def test_explicit_three_scoped_sibling_without_native_substitution(self):
        self.require_scoped()
        source, out = self.fixture()
        manifest = self.receipt(source, out, '--engine', 'three', '--apply-scoped')
        self.audit_sibling(out, manifest)
        preview = manifest['preview']
        self.assertEqual(preview['requested_engine'], 'three')
        if os.environ.get('STUDIO3D_ADAPTIVE_REQUIRE_WEBGL2') == '1':
            self.assertEqual(preview['status'], 'rendered', preview['reason'])
            self.assertEqual(preview['observed_backend'], 'three-webgl2')
        if preview['status'] == 'rendered':
            self.assertIn('three', preview['observed_backend'].lower())
            self.assertEqual(manifest['status'], 'completed')
        else:
            self.assertEqual(manifest['status'], 'partial')
            self.assertTrue(manifest['status_details'])
        self.assertNotIn('candidate_native', manifest)
        self.assertNotIn('baseline_native', manifest)
        self.assertNotIn('fallback', manifest)
        self.assertFalse((out/'native').exists())

    def test_missing_blender_is_partial_for_scoped_only(self):
        self.require_scoped()
        source, out = self.fixture()
        missing = source.with_name('nonexistent-blender-for-availability-test')
        self.assertFalse(missing.exists())
        env = dict(os.environ, STUDIO3D_BLENDER=str(missing))
        no_scope = self.receipt(source, out, '--engine', 'blender', env=env)
        self.assertEqual(no_scope['status'], 'completed', 'No-apply R2 result mapping changed')
        self.assertEqual(no_scope['candidate']['status'], 'not_requested')
        self.assertEqual(no_scope['preview']['status'], 'unavailable')
        self.assertIsNone(no_scope['preview']['observed_backend'])

        scoped_out = source.with_name('scoped-without-blender')
        scoped = self.receipt(source, scoped_out, '--engine', 'blender', '--apply-scoped', env=env)
        self.assertEqual(scoped['status'], 'partial')
        self.assertEqual(scoped['preview']['status'], 'unavailable')
        self.assertEqual(scoped['candidate_native']['status'], 'skipped')
        self.assertIn('no duplicate', scoped['candidate_native']['reason'].lower())
        self.assertFalse((scoped_out/'candidate-native').exists())
        self.assertIsNone(scoped['candidate_native'].get('observed_backend'))
        self.assertNotIn('fallback', scoped)
        self.assertIsInstance(scoped['status_details'], list)
        self.assertTrue(scoped['status_details'])
        reasons = json.dumps(scoped['status_details']).lower()
        self.assertIn('preview', reasons)
        self.assertIn('native', reasons)
        self.assertEqual(no_scope['scene']['sha256'], scoped['scene']['sha256'])
        self.audit_sibling(scoped_out, scoped)

        # Missing both backends must not retry the native baseline or launch
        # candidate-native just because the geometric sibling exists.
        env['STUDIO3D_CHROME'] = str(missing.with_name('nonexistent-chromium-for-availability-test'))
        auto_out = source.with_name('scoped-auto-without-renderers')
        auto = self.receipt(source, auto_out, '--engine', 'auto', '--apply-scoped', env=env)
        self.assertEqual(auto['status'], 'partial')
        self.assertEqual(auto['fallback']['status'], 'unavailable')
        attempts = auto['plan']['realized_preview']['attempts']
        self.assertEqual([attempt['route'] for attempt in attempts], ['three', 'blender'])
        self.assertEqual(auto['candidate_native']['status'], 'skipped')
        self.assertFalse((auto_out/'baseline-native').exists())
        self.assertFalse((auto_out/'candidate-native').exists())
        self.audit_sibling(auto_out, auto)

    def test_stale_lens_control_refused_before_creating_candidate(self):
        self.require_scoped()
        from studio3d.adaptive_craft import build
        from studio3d.adaptive_direction import apply_proposal
        from studio3d.adaptive_plan import plan

        contract = plan(BENCH, engine='three')
        built = build(contract)
        self.assertEqual(built['status'], 'built')
        source, out = self.fixture()
        original = source.with_name('original-scene.json')
        original.write_text(json.dumps(built['scene']), encoding='utf-8')
        original_hash = hashlib.sha256(original.read_bytes()).hexdigest()
        altered_scene = deepcopy(built['scene'])
        altered_scene['lens_mm'] += 1
        altered = source.with_name('stale-camera-scene.json')
        altered.write_text(json.dumps(altered_scene), encoding='utf-8')
        altered_hash = hashlib.sha256(altered.read_bytes()).hexdigest()
        out.mkdir()
        result = apply_proposal(altered, contract, built['observations'], out)
        self.assertEqual(result['status'], 'rejected')
        self.assertTrue(result['reason'])
        self.assertNotIn('scene', result.get('artifacts', {}))
        decision = json.loads(self.safe_artifact(
            out, result['artifacts']['receipt']).read_text(encoding='utf-8'))['decision']
        self.assertEqual(decision['disposition'], 'rejected')
        self.assertEqual(hashlib.sha256(original.read_bytes()).hexdigest(), original_hash)
        self.assertEqual(hashlib.sha256(altered.read_bytes()).hexdigest(), altered_hash)

    def audit_cpu_pair(self, out, manifest):
        from PIL import Image

        self.audit_sibling(out, manifest)
        preview = manifest['preview']
        self.assertIn(preview['requested_engine'], ('auto', 'blender'))
        if preview['requested_engine'] == 'blender':
            self.assertNotIn('fallback', manifest)
            self.assertEqual(preview['artifact_root'], 'preview')
        if 'baseline_native' in manifest:
            self.assertEqual(preview['requested_engine'], 'auto')
            baseline = manifest['baseline_native']
            baseline_dir = out/'baseline-native'
        else:
            self.assertIn(preview['artifact_root'], ('preview', 'native'))
            baseline = preview
            baseline_dir = out/preview['artifact_root']
        native = []
        pair = (
            (baseline, baseline_dir, manifest['scene']['sha256']),
            (manifest['candidate_native'], out/'candidate-native', manifest['candidate']['scene_sha256']),
        )
        for stage, root, expected_scene_hash in pair:
            self.assertEqual(stage['status'], 'rendered', stage.get('reason'))
            backend = stage['observed_backend'].lower()
            self.assertIn('blender', backend)
            self.assertIn('cpu', backend)
            artifacts = stage['artifacts']
            for key in ('source', 'glb', 'hero', 'alternate', 'receipt'):
                self.safe_artifact(root, artifacts[key])
            receipt = json.loads(self.safe_artifact(root, artifacts['receipt']).read_text(encoding='utf-8'))
            self.assertEqual(receipt['scene_sha256'], expected_scene_hash)
            for name in ('source', 'glb', 'hero', 'alternate'):
                artifact = self.safe_artifact(root, artifacts[name])
                self.assertEqual(hashlib.sha256(artifact.read_bytes()).hexdigest(), receipt['hashes'][artifacts[name]])
            for controls in receipt['captures'].values():
                self.assertEqual((controls['width'], controls['height']), (256, 192))
                self.assertEqual((controls['device'], controls['engine']), ('CPU', 'CYCLES'))
            self.assertEqual(set(receipt['captures']), {'hero', 'alternate'})
            reopened = receipt['native']
            self.assertEqual(reopened['setup'], 'fresh-process, autoexec disabled')
            self.assertEqual(reopened['units'], 'm')
            self.assertTrue({'base', 'stage', 'upright'} <= set(reopened['meshes']))
            interchange = receipt['glb']
            self.assertTrue(interchange['validated'])
            self.assertEqual(interchange['errors'], 0)
            self.assertEqual(interchange['coordinates'], 'right-handed Y-up')
            self.assertEqual(interchange['units'], 'm')
            for name in ('base', 'stage', 'upright'):
                mesh = interchange['meshes'][name]
                self.assertTrue({'NORMAL', 'POSITION', 'TEXCOORD_0'} <= set(mesh['attributes']))
                self.assertTrue(mesh['material'])
            native.append(receipt)
            blend = self.safe_artifact(root, artifacts['source'])
            self.assertEqual(blend.suffix, '.blend')
            with self.safe_artifact(root, artifacts['glb']).open('rb') as glb:
                self.assertEqual(glb.read(4), b'glTF')
            for name in ('hero', 'alternate'):
                with Image.open(self.safe_artifact(root, artifacts[name])) as image:
                    self.assertEqual(image.size, (256, 192))
                    self.assertIsNone(image.convert('RGB').getcolors(maxcolors=3), 'Blank CPU capture')
        baseline, candidate = native
        self.assertEqual(baseline['captures'], candidate['captures'], 'Camera, light or render controls drifted')
        for name in ('base', 'stage'):
            self.assertEqual(baseline['native']['editable'][name], candidate['native']['editable'][name])
            self.assertEqual(baseline['native']['meshes'][name], candidate['native']['meshes'][name])
            self.assertEqual(baseline['glb']['meshes'][name], candidate['glb']['meshes'][name])
        before, after = (next(contact for contact in row['native']['contacts']
                              if contact['above'] == 'upright' and contact['below'] == 'base')
                         for row in native)
        self.assertEqual(before['coverage'], 'complete')
        self.assertEqual(after['coverage'], 'complete')
        self.assertFalse(before['contact_pass'])
        self.assertAlmostEqual(before['min_gap_m'], .003, places=6)
        self.assertTrue(after['contact_pass'])
        self.assertLessEqual(max(abs(after['min_gap_m']), abs(after['max_gap_m'])), .0002)

    def test_cpu_blender_pair_opt_in(self):
        if os.environ.get('STUDIO3D_ADAPTIVE_RUN_CPU') != '1':
            self.skipTest('CPU Blender render pair is opt-in; use archived or scheduled bounded native proof.')
        self.require_scoped()
        source, out = self.fixture()
        manifest = self.receipt(source, out, '--engine', 'blender', '--apply-scoped', timeout=180)
        self.audit_cpu_pair(out, manifest)

    def test_hardware_readback_requires_known_adapter(self):
        expected = os.environ.get('STUDIO3D_ADAPTIVE_EXPECT_HARDWARE_BACKEND')
        if not expected:
            self.skipTest('No named/independently provisioned hardware renderer; CPU/diagnostic allowed.')
        source, out = self.fixture()
        preview = self.receipt(source, out, '--engine', 'three')['preview']
        self.assertEqual(preview['status'], 'rendered')
        self.assertEqual(preview['observed_backend'], expected)
        self.assertNotRegex(expected.lower(), 'software|swiftshader|llvmpipe|diagnostic')
        self.safe_artifact(out/'preview', preview['artifacts']['hero'])
        proof = json.loads(self.safe_artifact(
            out/'preview', preview['artifacts']['receipt']).read_text(encoding='utf-8'))
        self.assertIs(proof['browser']['software'], False)
        self.assertIs(proof['browser'].get('hardware_verified'), True, 'Adapter presence is not hardware proof')
