"""Post-fit relight evidence: independent lamp responses and protected hold-out crops."""
import math

import numpy as np

from .base import require


def _limit(value, lo, hi, name):
    require(type(value) in (int, float) and lo <= value <= hi, 'Invalid '+name)
    return float(value)


def _plate(image, shape=None):
    a = np.asarray(image)
    require(a.ndim == 3 and min(a.shape[:2]) >= 8 and a.shape[2] == 3
            and a.shape[0]*a.shape[1] <= 8_294_400
            and (shape is None or a.shape == shape), 'Use registered H x W x 3 plates')
    require(np.issubdtype(a.dtype, np.floating) and np.isfinite(a).all()
            and a.min() >= 0. and a.max() <= 100_000.,
            'Use finite nonnegative scene-linear RGB float plates, not quantized display plates')
    return a


def _zone(mask, shape):
    a = np.asarray(mask)
    require(a.shape == shape[:2] and a.dtype == np.bool_ and a.sum() >= 16,
            'Expected registered boolean mask containing at least 16 pixels')
    return a


def _name(name):
    return type(name) is str and 0 < len(name) <= 120 and name == name.strip()


def guard_relight(*, hero_id, holdout_id, dark, isolated, repeat_pair, fit_mask,
                  target, before, after, protected, min_signal=.001,
                  max_condition=30., noise_multiple=6., frame_margin=.001):
    """Return a conditional evidence verdict, never new gains or a render.

    dark, isolated[name] and repeat_pair[0/1] are ungraded linear RGB from
    the registered fitting camera; the pair is the same lit state at two seeds.
    target/before/after belong to a different locked camera (same crop/scale).
    protected maps region names to {mask, max_mae, max_regression}; tolerances
    are scene-linear RGB units, fixed before evaluating the candidate.
    """
    require(_name(hero_id) and _name(holdout_id) and hero_id != holdout_id,
            'Provide separate fitting and held-out view IDs')
    require(isinstance(isolated, dict) and 1 <= len(isolated) <= 12 and all(map(_name, isolated)),
            'Provide 1..12 uniquely named isolated light plates')
    require(isinstance(repeat_pair, (tuple, list)) and len(repeat_pair) == 2,
            'Supply two independent captures of unchanged lit fitting state')
    require(isinstance(protected, dict) and 1 <= len(protected) <= 16 and all(map(_name, protected)),
            'Supply 1..16 named held-out protected regions')
    min_signal = _limit(min_signal, 1e-8, 1000., 'minimum signal')
    condition_cap = _limit(max_condition, 1., 1000., 'normalized condition cap')
    noise_multiple = _limit(noise_multiple, 1., 100., 'noise multiple')
    frame_margin = _limit(frame_margin, 1e-8, 1000., 'minimum held-out frame improvement')

    dark = _plate(dark)
    mask = _zone(fit_mask, dark.shape)
    # Deterministic bounded samples, distributed through the same eligible pixels.
    index = np.flatnonzero(mask)
    if len(index) > 65_536:
        index = index[np.linspace(0, len(index)-1, 65_536, dtype=np.int64)]

    def sample(image):
        return _plate(image, dark.shape).reshape(-1, 3)[index].astype(np.float64).ravel()

    fixed = sample(dark)
    # No zero-clamping: signed differences preserve diagnostic render noise.
    basis = np.column_stack([sample(plate)-fixed for plate in isolated.values()])
    delta = sample(repeat_pair[0])-sample(repeat_pair[1])
    noise = float(np.sqrt(np.mean(delta**2)/2.))
    norm = np.linalg.norm(basis, axis=0)
    singular = np.linalg.svd(basis, compute_uv=False)
    min_mode = float(singular[-1]/math.sqrt(len(fixed)))
    threshold = max(min_signal, noise_multiple*noise)
    condition = None
    if (norm > 0.).all():
        unit_s = np.linalg.svd(basis/norm, compute_uv=False)
        if unit_s[-1] > np.finfo(float).eps*unit_s[0]*max(basis.shape):
            condition = float(unit_s[0]/unit_s[-1])

    target = _plate(target)
    before_error = abs(_plate(before, target.shape).astype(np.float64)-target)
    after_error = abs(_plate(after, target.shape).astype(np.float64)-target)
    paired = dict(before_mae=float(before_error.mean()), after_mae=float(after_error.mean()))
    regions = {}
    regressions = []
    for name, spec in protected.items():
        require(isinstance(spec, dict) and set(spec) == {'mask', 'max_mae', 'max_regression'},
                'Expected a mask and both acceptance bounds for '+name)
        z = _zone(spec['mask'], target.shape)
        absolute = _limit(spec['max_mae'], 0., 1000., 'region max MAE')
        regression = _limit(spec['max_regression'], 0., 1000., 'region max regression')
        e0, e1 = float(before_error[z].mean()), float(after_error[z].mean())
        ok = e1 <= absolute and e1-e0 <= regression
        regions[name] = dict(pixels=int(z.sum()), before_mae=e0, after_mae=e1,
                             max_mae=absolute, max_regression=regression, passed=ok)
        if not ok:
            regressions.append(name)

    failures = []
    if condition is None or condition > condition_cap:
        failures.append('Confounded light responses; regroup lamps or use another fitting view.')
    if min_mode <= threshold:
        failures.append('Weakest light-response mode is below the declared repeat/noise margin.')
    if paired['before_mae']-paired['after_mae'] < frame_margin:
        failures.append('Held-out full-frame improvement is below the declared margin.')
    if regressions:
        failures.append('Held-out protected regions failed: '+', '.join(regressions))
    return dict(status='rejected' if failures else 'passed_evidence_only', failures=failures,
                domain='ungraded scene-linear RGB', visual_review='not_assessed',
                hero=dict(id=hero_id, pixels=len(fixed)//3, normalized_condition=condition,
                          max_condition=condition_cap, light_rms={k:float(v/math.sqrt(len(fixed)))
                          for k,v in zip(isolated, norm, strict=True)}, min_mode_rms=min_mode,
                          repeat_noise_rms=noise, min_mode_threshold=threshold),
                holdout=dict(id=holdout_id, min_frame_improvement=frame_margin,
                             regions=regions, **paired))
