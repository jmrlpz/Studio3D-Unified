"""Calibrated thin-lens depth-of-field diagnostics for isolated circular point targets."""
import argparse
import math
import sys
from pathlib import Path

import numpy as np

from .base import encode, read, require, stamp


def _num(value, low, high, name):
    require(type(value) in (int, float) and low <= value <= high, 'Invalid ' + name)
    return float(value)


def _settings(data):
    require(isinstance(data, dict) and set(data) == {'focus_m', 'f_number'}, 'Expected focus_m and f_number')
    return (_num(data['focus_m'], .01, 10000, 'focus_m'), _num(data['f_number'], .25, 128, 'f_number'))


def diameter_px(focal_mm, focal_px, focus_m, f_number, depth_m):
    """Ideal perspective ray-camera, parallel to the image plane (axial depths, metres)."""
    return focal_mm * .001 * focal_px / f_number * abs(1 / depth_m - 1 / focus_m)


def _moments(patch):
    """Intensity-normalized 2-D central second moments in linear radiance."""
    a = np.asarray(patch, dtype=np.float64)
    require(a.ndim == 2 and 7 <= min(a.shape) and max(a.shape) <= 512, 'Expected a 7..512px linear patch')
    require(np.isfinite(a).all() and a.min() >= 0, 'Require nonnegative finite linear radiance')
    total = float(a.sum())
    require(total > 0, 'Empty point target')
    w = a / total
    rim = np.ones(a.shape, dtype=bool)
    rim[2:-2, 2:-2] = False
    require(w[rim].sum() < .005, 'Point target spills into the patch border; enlarge or isolate')
    y, x = np.indices(a.shape, dtype=float)
    center = np.array([(w*x).sum(), (w*y).sum()])
    x -= center[0]
    y -= center[1]
    cov = np.array([[(w*x*x).sum(), (w*x*y).sum()], [(w*x*y).sum(), (w*y*y).sum()]])
    return center, cov


def measure_psf(sharp, blurred):
    """Equivalent uniform-disk diameter in pixels from matched black-background luminance patches."""
    require(np.shape(sharp) == np.shape(blurred), 'Matched patch dimensions required')
    p, c = _moments(sharp)
    q, d = _moments(blurred)
    delta = d-c
    vals = np.linalg.eigvalsh(delta)
    require(np.linalg.norm(p-q) <= .75, 'Centroid shifted; check registration, lens shift or occlusion')
    require(vals[0] >= -.10, 'Blur calibration narrower than the pinhole; check masks')
    require(vals[1]-vals[0] <= max(.40, .32*max(0., vals.sum())),
            'Directional or noncircular blur; do not infer disk aperture')
    # A uniform disk of radius R adds R^2/4 to each axis variance.
    return math.sqrt(max(0., 8.*float(vals.sum())))


def _samples(items, label):
    n = 4 if label == 'training' else 2
    require(isinstance(items, list) and n <= len(items) <= 64, f'Use {n}..64 {label} observations')
    ids, z, d = [], [], []
    for row in items:
        require(isinstance(row, dict) and set(row) == {'id', 'depth_m', 'diameter_px'}, 'Malformed '+label+' observation')
        ident = row['id']
        require(type(ident) is str and 0 < len(ident.strip()) <= 120, 'Invalid observation id')
        ids.append(ident)
        z.append(_num(row['depth_m'], .01, 10000, 'depth_m'))
        d.append(_num(row['diameter_px'], 0, 16384, 'diameter_px'))
    return ids, np.asarray(z), np.asarray(d)


def _estimate(z, d, scale, tol):
    # Generate two-point hypotheses for unsigned blur. Score training observations only.
    k = 1/z
    i, j = np.triu_indices(len(k), 1)
    A, F = [], []
    for si, sj in [(1, 1), (1, -1), (-1, 1), (-1, -1)]:
        slope = (si*d[i] - sj*d[j]) / (k[i]-k[j])
        valid = (slope >= scale/128) & (slope <= scale/.25)
        a = slope[valid]
        f = k[i[valid]] - si*d[i[valid]]/a
        ok = (f >= 1/10000) & (f <= 1/.01)
        A.extend(a[ok])
        F.extend(f[ok])
    if not A:
        return None
    a, f = np.asarray(A), np.asarray(F)  # slope, reciprocal focus
    err = abs(a[:,None]*abs(k-f[:,None])-d)
    # Prefer large consensus, then minimum clipped residual (deterministic tie break).
    best = int(np.lexsort((np.minimum(err, 2*tol).sum(axis=1), -(err <= tol).sum(axis=1)))[0])
    slope, center, inliers = a[best], f[best], err[best] <= tol
    if inliers.sum() < max(4, math.ceil(.75*len(k))):
        return None
    for _ in range(3):
        signed = np.sign(k-center)*d
        slope, intercept = np.linalg.lstsq(np.column_stack([k[inliers], np.ones(inliers.sum())]),
                                             signed[inliers], rcond=None)[0]
        if not scale/128 <= slope <= scale/.25:
            return None
        center = -intercept/slope
        if not 1/10000 <= center <= 1/.01:
            return None
        predicted = slope*abs(k-center)
        good = abs(predicted-d) <= tol
        if np.array_equal(good, inliers):
            break
        inliers = good
        if inliers.sum() < max(4, math.ceil(.75*len(k))):
            return None
    else:
        return None  # unstable membership; no diagnosis
    # Demand TWO resolved, separated depth probes on each limb, rather than extrapolating focus.
    for side in [-1, 1]:
        extent = slope*side*(k-center)
        resolved = extent[inliers & (extent > tol)]
        if len(resolved) < 2 or np.ptp(resolved) < 2*tol:
            return None
    return 1/center, scale/slope, inliers


def diagnose(request):
    """Pure advisory: return a JSON-safe decision; never read scenes or apply lens settings."""
    require(isinstance(request, dict) and set(request) == {
        'version', 'focal_mm', 'focal_px', 'baseline', 'tolerance_px', 'training', 'held_out'
    } and type(request['version']) is int and request['version'] == 1, 'Expected optics request v1')
    fmm = _num(request['focal_mm'], 1, 2000, 'focal_mm')
    fpx = _num(request['focal_px'], 1, 2000000, 'focal_px')
    tol = _num(request['tolerance_px'], .01, 16, 'tolerance_px')
    s0, n0 = _settings(request['baseline'])
    ids, z, d = _samples(request['training'], 'training')
    hids, hz, hd = _samples(request['held_out'], 'held-out')
    require(len(set(ids+hids)) == len(ids+hids), 'Use unique observation IDs across partitions')
    require(len(np.unique(np.r_[z,hz])) == len(z)+len(hz), 'Use distinct axial depths across partitions')
    scale = .001*fmm*fpx
    fit = _estimate(z, d, scale, tol)
    report = dict(version=1, request_sha256=stamp(request), model='paraxial-circular-pupil',
                  visual_review='not_assessed',
                  status='insufficient_evidence', recommended_settings=None, tolerance_px=tol)
    if fit is None:
        return dict(report, reason='No stable two-sided depth/blur consensus. Recheck lens, depths and sharp controls.')
    s, n, mask = fit
    def compare(names, depth, target):
        before = diameter_px(fmm, fpx, s0, n0, depth)
        after = diameter_px(fmm, fpx, s, n, depth)
        return [dict(id=ident, observed_px=float(ob), before_px=float(b), after_px=float(a),
                     before_error_px=float(abs(b-ob)), after_error_px=float(abs(a-ob)))
                for ident, ob, b, a in zip(names, target, before, after, strict=True)]
    train, held = compare(ids, z, d), compare(hids, hz, hd)
    report.update(training=train, held_out=held, training_outlier_ids=[i for i, m in zip(ids, mask) if not m],
                  candidate_settings=dict(focus_m=float(s), f_number=float(n)))
    signed = scale/n*(1/hz-1/s)
    if min(signed) >= -tol or max(signed) <= tol:
        return dict(report, reason='Held-out probes do not independently bracket focus with resolved blur')
    e0 = np.array([r['before_error_px'] for r in held])
    e1 = np.array([r['after_error_px'] for r in held])
    report.update(held_out_before_mae_px=float(e0.mean()), held_out_after_mae_px=float(e1.mean()))
    if any(e1 > tol) or any(e1 > e0 + tol):
        return dict(report, status='rejected', reason='Candidate misses a protected target or regresses outside tolerance')
    if e0.mean()-e1.mean() <= tol:
        return dict(report, status='unchanged', reason='Average held-out gain does not exceed measurement tolerance')
    return dict(report, status='recommended', recommended_settings=report['candidate_settings'],
                reason='Two-sided calibration; held-out probes improved within tolerance. Verify on a native copy.')


def _readback_matches(a, b):
    return math.isclose(a, b, rel_tol=2e-6, abs_tol=2e-7)


def _same_report(candidate, expected):
    # Reports can be round-tripped between NumPy's own runtime and Blender's
    # bundled runtime. Permit tiny numerical noise, not altered evidence.
    if isinstance(expected, dict):
        return (isinstance(candidate, dict) and candidate.keys() == expected.keys()
                and all(_same_report(candidate[k], v) for k, v in expected.items()))
    if isinstance(expected, list):
        return (isinstance(candidate, list) and len(candidate) == len(expected)
                and all(_same_report(a, b) for a, b in zip(candidate, expected)))
    if type(expected) is float:
        return type(candidate) in (float, int) and math.isclose(candidate, expected, rel_tol=1e-9, abs_tol=1e-10)
    return type(candidate) is type(expected) and candidate == expected


def _native_camera_profile(scene, camera):
    # Intentionally bounded to Cycles' circular, perspective, metre-scale
    # model. This validates live parameters; it is not observation provenance.
    require(scene.camera == camera and camera.type == 'CAMERA'
            and scene.objects.get(camera.name) == camera,
            'Expected the active perspective camera of the supplied scene')
    cam, render = camera.data, scene.render
    require(cam.type == 'PERSP' and cam.sensor_fit in ('HORIZONTAL', 'VERTICAL')
            and abs(cam.shift_x) < 1e-7 and abs(cam.shift_y) < 1e-7,
            'Use explicit horizontal/vertical sensor fit and an unshifted perspective camera')
    require(cam.library is None and cam.override_library is None and cam.is_editable
            and cam.users == 1 and tuple(camera.users_scene) == (scene,),
            'Use editable camera data owned by one object in one scene')
    require(cam.animation_data is None,
            'Camera data is animated or driven; use a manually controlled static camera datablock')
    require(render.engine == 'CYCLES' and render.resolution_percentage == 100
            and render.pixel_aspect_x == render.pixel_aspect_y
            and not (render.use_border or render.use_multiview or render.use_motion_blur),
            'Require Cycles, 100% square-pixel output and no border, multiview or motion blur')
    require(_readback_matches(scene.unit_settings.scale_length, 1.),
            'Native depth-of-field application requires one metre per Blender unit')
    dof = cam.dof
    require(dof.use_dof and dof.focus_object is None and dof.aperture_blades == 0
            and _readback_matches(dof.aperture_ratio, 1.)
            and not (dof.is_property_readonly('focus_distance') or dof.is_property_readonly('aperture_fstop')),
            'Require editable manual depth of field with a circular aperture and no focus object')
    if cam.sensor_fit == 'HORIZONTAL':
        focal_px = render.resolution_x * cam.lens / cam.sensor_width
    else:
        focal_px = render.resolution_y * cam.lens / cam.sensor_height
    return dof, dict(camera=camera.name, scene=scene.name, frame=scene.frame_current,
                     sensor_fit=cam.sensor_fit, focal_mm=float(cam.lens), focal_px=float(focal_px),
                     width=render.resolution_x, height=render.resolution_y)


def apply_native_dof(scene, camera, request, report):
    """Apply a verified DOF recommendation to trusted live bpy RNA; no file save.

    The caller controls provenance of measurements and saves a fresh derivative.
    Only focus_distance and aperture_fstop may change. Failed write/readback
    restores both original values or explicitly requires discarding the session.
    """
    expected = diagnose(request)
    require(expected['status'] == 'recommended' and _same_report(report, expected),
            'Missing, stale or rejected optics recommendation; rerun diagnosis on the original request')
    dof, profile = _native_camera_profile(scene, camera)
    require(all(_readback_matches(profile[k], request[k]) for k in ('focal_mm', 'focal_px')),
            'Locked focal length or calibration resolution/sensor no longer matches')
    previous = (float(dof.focus_distance), float(dof.aperture_fstop))
    require(all(_readback_matches(a, b) for a, b in zip(previous, _settings(request['baseline']))),
            'Live focus or f-number differs from the locked baseline')
    proposed = _settings(expected['recommended_settings'])
    try:
        dof.focus_distance, dof.aperture_fstop = proposed
        applied = (float(dof.focus_distance), float(dof.aperture_fstop))
        require(all(_readback_matches(a, b) for a, b in zip(applied, proposed)),
                'Native camera did not retain the recommendation')
    except Exception as apply_error:
        try:
            dof.focus_distance, dof.aperture_fstop = previous
            require((dof.focus_distance, dof.aperture_fstop) == previous, 'Rollback readback mismatch')
        except Exception as rollback_error:
            raise RuntimeError('Could not restore native camera; discard session without saving') from rollback_error
        raise ValueError('Native optics application failed; original values restored') from apply_error
    return dict(status='applied_in_memory', profile=profile, persisted=False,
                before=dict(zip(('focus_m', 'f_number'), previous)),
                after=dict(zip(('focus_m', 'f_number'), applied)))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('request', type=Path)
    args = parser.parse_args(argv)
    try:
        print(encode(diagnose(read(args.request))))
    except (OSError, TypeError, ValueError) as exc:
        print(encode(dict(status='invalid_request', error=str(exc))), file=sys.stderr)
        return 2
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
