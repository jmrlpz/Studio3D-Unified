"""Fit an opaque dielectric to registered HDR swatch + Lambert reference measurements."""
import argparse
import math
from functools import lru_cache
import sys
from pathlib import Path

from .base import digest, read, require, root_dir, stamp, write
from .tech_materials_orm import orm_roughness
from .tech_materials_finish import choose_finish, validate_finish
from .tech_materials_native import apply_principled, restore_principled, stage_masked_roughness

INPUT = 'studio3d.material-observations.v1'
OUTPUT = 'studio3d.material-calibration.v1'
R = (.10, .95)
I = (1.08, 2.25)


def number(x, name, low, high):
    require(type(x) in (int, float) and low <= x <= high and math.isfinite(x),
            f'{name} must be a finite number in [{low}, {high}]')
    return float(x)


def triple(value, name, low, high):
    import numpy as np
    require(isinstance(value, (list, tuple)) and len(value) == 3, f'{name}: require three numbers')
    return np.array([number(x, name, low, high) for x in value], dtype=float)


def unit(v, name):
    import numpy as np
    v = triple(v, name, -1, 1)
    require(abs(np.linalg.norm(v)-1) < .001 and v[2] >= .10,
            f'{name}: require surface-to-source unit vector with local z >= .10')
    return v / np.linalg.norm(v)


def geom(light, view):
    import numpy as np
    h = (light + view) / np.linalg.norm(light + view)
    return [light[2], view[2], h[2], np.clip(view @ h, 0, 1)]


def params(r, i, rgb):
    import numpy as np
    return dict(roughness=float(r), ior=float(i), base_rgb=np.asarray(rgb).tolist())


@lru_cache(maxsize=1)
def _validator():
    from jsonschema import Draft202012Validator
    return Draft202012Validator(read(Path(__file__).resolve().parents[1]/'schemas/tech-materials.v1.json'))


def prepare(job):
    import numpy as np
    issue = next(_validator().iter_errors(job), None)
    if issue is not None:
        raise ValueError(f"{'.'.join(map(str, issue.path)) or 'request'}: {issue.message[:160]}")
    require(isinstance(job, dict) and job.get('schema') == INPUT and
            job.get('encoding') == 'scene-linear' and job.get('material') == 'opaque-isotropic-dielectric',
            'Only scene-linear opaque-isotropic-dielectric measurements are supported')
    q = job.get('initial')
    require(isinstance(q, dict), 'Missing initial material')
    initial = params(number(q.get('roughness'), 'roughness', *R), number(q.get('ior'), 'ior', *I),
                     triple(q.get('base_rgb'), 'base_rgb', 0, 1))
    rho = number(job.get('reference_reflectance'), 'reference_reflectance', .02, 1)
    noise = job.get('repeat_error')
    require(isinstance(noise, dict), 'Declare repeat_error in calibrated units')
    a = number(noise.get('absolute'), 'absolute repeat error', 1e-6, .25)
    b = number(noise.get('relative'), 'relative repeat error', 0, .5)
    rows = job.get('measurements')
    require(isinstance(rows, list) and 6 <= len(rows) <= 128, 'Require 6 to 128 measurements')
    seen = set()
    parts = {p: [] for p in ['train', 'holdout']}
    skipped = []
    for row in rows:
        require(isinstance(row, dict), 'Invalid measurement')
        key, split = row.get('id'), row.get('split')
        require(isinstance(key, str) and 0 < len(key) <= 100 and key not in seen, 'IDs must be unique strings')
        seen.add(key)
        require(split in parts, 'Unknown split')
        clipped = row.get('clipped')
        require(type(clipped) is bool, 'Declare clipped on each measurement')
        if clipped:
            skipped.append(key)
            continue
        g = geom(unit(row.get('light'), 'light'), unit(row.get('view'), 'view'))
        sample = triple(row.get('rgb'), 'rgb', 0, 1e8)
        ref = triple(row.get('reference_rgb'), 'reference_rgb', 1e-8, 1e8)
        y = rho * sample / ref
        # Under this isotropic reciprocal model, spinning both directions or swapping
        # light and camera gives no independent control. Compare angular invariants.
        identity = np.degrees(np.arccos(np.clip([*sorted(g[:2]), g[3]], -1, 1)))
        parts[split].append((key, g, y, a + b*y, identity))
    require(len(parts['train']) >= 4 and len(parts['holdout']) >= 2,
            'Need at least four unclipped training and two unclipped withheld measurements')
    prior = [x[4] for x in parts['train']]
    for item in parts['holdout']:
        require(all(np.max(np.abs(item[4]-x)) >= 1 for x in prior),
                'Withheld lighting must differ by >=1 degree from training and other withheld geometry')
        prior.append(item[4])
    data = {}
    for p, rr in parts.items():
        ids, g, y, e, _ = zip(*rr)
        data[p] = list(ids), np.asarray(g), np.asarray(y), np.asarray(e)
    return initial, data, skipped


def fresnel(c, index):
    """External unpolarized dielectric Fresnel reflectance; c is incidence cosine."""
    import numpy as np
    ct = np.sqrt(1 - (1 - c*c)/index**2)
    s = (c-index*ct)/(c+index*ct)
    p = (index*c-ct)/(index*c+ct)
    return .5*(s*s+p*p)


def terms(g, roughness, indices):
    """Calibrated response = diffuse coefficient * linear base + achromatic GGX return."""
    import numpy as np
    nl, nv, nh, vh = g.T
    ri = np.asarray(indices)[:, None]
    a2 = roughness**4  # alpha = perceptual roughness squared
    den = nh*nh*(a2-1)+1
    def g1(z):
        return 2*z/(z+np.sqrt(a2+(1-a2)*z*z))
    spec = (fresnel(vh, ri)*a2*g1(nl)*g1(nv) /
            (den*den*4*nl*nv))
    # Simple two-interface diffuse attenuation. Not a clone of Principled BSDF.
    diffuse = (1-fresnel(nl, ri))*(1-fresnel(nv, ri))
    return diffuse, spec


def evaluate(data, p):
    import numpy as np
    ids, g, y, e = data
    d, s = terms(g, p['roughness'], [p['ior']])
    pred = d[0, :, None]*p['base_rgb']+s[0, :, None]
    residual = pred-y
    rms = np.sqrt(np.mean(np.square(residual/e), axis=1))
    return dict(rms_repeat_units=float(np.sqrt(np.mean(rms*rms))),
                mae=float(np.mean(np.abs(residual))),
                rows=[dict(id=k, observed=o.tolist(), predicted=v.tolist(), rms_repeat_units=float(r))
                      for k, o, v, r in zip(ids, y, pred, rms, strict=True)])


def surface(data, rr, ii):
    """Profile out the three linear color components at every non-linear grid point."""
    import numpy as np
    _, g, y, e = data
    weights = 1/e**2
    scores, colors = [], []
    for r in rr:
        d, s = terms(g, r, ii)
        d, s = d[..., None], s[..., None]
        rgb = np.clip(np.sum(weights*d*(y-s), axis=1)/np.sum(weights*d*d, axis=1), 0, 1)
        err = (d*rgb[:, None, :]+s-y)/e
        scores.append(np.sqrt(np.mean(err*err, axis=(1, 2))))
        colors.append(rgb)
    return np.array(scores), np.array(colors)


def solve(data):
    import numpy as np
    # Global bounded search plus sub-cell refinement; no withheld data enters here.
    rr, ii = np.linspace(*R, 52), np.linspace(*I, 66)
    coarse, rgb0 = surface(data, rr, ii)
    r0, i0 = np.unravel_index(coarse.argmin(), coarse.shape)
    dr, di = rr[1]-rr[0], ii[1]-ii[0]
    rf = np.linspace(max(R[0], rr[r0]-1.5*dr), min(R[1], rr[r0]+1.5*dr), 41)
    ix = np.linspace(max(I[0], ii[i0]-1.5*di), min(I[1], ii[i0]+1.5*di), 41)
    fine, rgb1 = surface(data, rf, ix)
    r1, i1 = np.unravel_index(fine.argmin(), fine.shape)
    proposal = params(rf[r1], ix[i1], rgb1[r1, i1])
    limit = math.hypot(float(fine.min()), 1.0)
    ranges = []
    for score, rg, ig, colors in [(coarse, rr, ii, rgb0), (fine, rf, ix, rgb1)]:
        u, v = np.nonzero(score <= limit)
        if len(u):
            ranges.append(np.column_stack((rg[u], ig[v], colors[u, v])))
    support = np.concatenate(ranges)
    lo, hi = support.min(0), support.max(0)
    return proposal, dict(roughness=[max(R[0], float(lo[0]-dr)), min(R[1], float(hi[0]+dr))],
                          ior=[max(I[0], float(lo[1]-di)), min(I[1], float(hi[1]+di))],
                          profiled_base_rgb_minmax=[lo[2:].tolist(), hi[2:].tolist()],
                          profile_rms_limit=limit, coarse_grid_shape=list(coarse.shape),
                          local_grid_shape=list(fine.shape), retained_grid_points=len(support))


def sensitivity(data, p):
    """Local, repeat-weighted Jacobian with columns scaled by permissible parameter span."""
    import numpy as np
    _, g, _, e = data
    def predict(r, i, rgb):
        d, s = terms(g, r, [i])
        return (d[0, :, None]*rgb + s[0, :, None])/e
    r, i, rgb = p['roughness'], p['ior'], np.array(p['base_rgb'])
    h = .0001
    cols = [(predict(r+h, i, rgb)-predict(r-h, i, rgb))*(R[1]-R[0])/(2*h),
            (predict(r, i+h, rgb)-predict(r, i-h, rgb))*(I[1]-I[0])/(2*h)]
    for c in np.eye(3):
        cols.append((predict(r, i, rgb+c*h)-predict(r, i, rgb-c*h))/(2*h))
    values = np.linalg.svd(np.column_stack([v.ravel() for v in cols]), compute_uv=False)
    return dict(singular_values=values.tolist(), weak_to_strong_ratio=float(values[-1]/values[0]),
                effective_rank=int(np.count_nonzero(values > values[0]*1e-6)))


def fit(request):
    import numpy as np
    initial, parts, skipped = prepare(request)
    p, ranges = solve(parts['train'])
    scores = {k: {tag: evaluate(data, v) for tag, v in [('initial', initial), ('proposal', p)]}
              for k, data in parts.items()}
    local = sensitivity(parts['train'], p)
    reasons = []
    if local['effective_rank'] < 5 or local['weak_to_strong_ratio'] < 1e-4:
        reasons.append('training geometry has near-dependent parameter responses; add peak and shoulder angles')
    if np.ptp(ranges['roughness']) > .15 or np.ptp(ranges['ior']) > .35:
        reasons.append('roughness/IOR not separately resolved at declared repeat error')
    if any(p[n] <= limits[0]+.003 or p[n] >= limits[1]-.003 for n, limits in [('roughness', R), ('ior', I)]):
        reasons.append('nonlinear fit reached a search boundary')
    for split, pair in scores.items():
        start = pair['initial']['rms_repeat_units']
        end = pair['proposal']['rms_repeat_units']
        if end > 3:
            reasons.append(split+': residual exceeds three repeat units; check model or capture')
        if start-end <= (1 if split == 'train' else .5):
            reasons.append(split+': insufficient improvement over initial material')
    for a, b in zip(scores['holdout']['initial']['rows'], scores['holdout']['proposal']['rows'], strict=True):
        if b['rms_repeat_units'] > a['rms_repeat_units'] + 1:
            reasons.append(f"withheld shot {a['id']} regressed")
    return dict(schema=OUTPUT, request_sha256=stamp(request), status='held' if reasons else 'accepted',
                initial=initial, proposal=p, selected=initial if reasons else p, reasons=reasons,
                train_support=ranges, local_sensitivity=local, scores=scores, skipped_clipped=skipped,
                model='GGX single scatter + two-interface attenuated Lambert, external medium air',
                note='Controlled swatch evidence only; intervals are sampled sensitivity diagnostics, not confidence bounds.')


def run(request, out):
    request, out = root_dir(request), root_dir(out)
    require(not out.exists(), 'Use a new output directory')
    result = fit(read(request))
    result['source_file_sha256'] = digest(request)
    result['solver_sha256'] = digest(Path(__file__))
    out.mkdir(parents=True, exist_ok=False)
    write(out/'report.json', result)
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_subparsers(dest='action', required=True).add_parser('fit')
    action.add_argument('request', type=Path)
    action.add_argument('--out', type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        report = run(args.request, args.out)
    except (ValueError, OSError) as ex:
        parser.exit(2, f'Material calibration: {ex}\n')
    print(f"{report['status']}: {args.out/'report.json'}")
    return 0


if __name__ == '__main__':
    sys.exit(main())
