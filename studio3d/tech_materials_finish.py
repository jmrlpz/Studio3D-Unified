"""Select a masked roughness trial from registered scene-linear renderer samples."""
from .base import require


def _view(frame, budget):
    import numpy as np
    from .tech_materials import triple
    require(isinstance(frame, dict), 'Require a measured material view')
    name, light = frame.get('id'), frame.get('illumination')
    require(all(isinstance(k, str) and 0 < len(k) <= 100 for k in [name, light]),
            'Supply view and independent illumination identifiers')
    src = frame.get('target')
    require(isinstance(src, list) and 8 <= len(src) <= 512, 'Use 8 to 512 registered linear RGB samples')
    n = len(src)
    def rgb(data):
        require(isinstance(data, list) and len(data) == n, 'Mismatched HDR sample count')
        return np.array([triple(x, 'linear HDR color', 0, 1e6) for x in data])
    observed, initial = rgb(src), rgb(frame.get('initial'))
    def indices(k):
        values = frame.get(k)
        require(isinstance(values, list) and 4 <= len(values) <= n and
                all(type(v) is int and 0 <= v < n for v in values) and len(set(values)) == len(values),
                f'{k}: provide four or more unique registered sample indices')
        return values
    edit, protect = indices('edit'), indices('protect')
    require(not set(edit) & set(protect), 'Edited/protected measurement masks overlap')
    tol = budget[0]+budget[1]*observed
    def score(render):
        render = rgb(render)
        residual = np.abs(render-observed)
        return dict(edit_mae=float(residual[edit].mean()),
                    edit_units=float((residual/tol)[edit].mean()),
                    protected_change_units=float((np.abs(render-initial)/tol)[protect].max()))
    return name, light, score, score(frame['initial'])


def _budget(tolerance):
    from .tech_materials import number
    require(isinstance(tolerance, dict), 'Declare measured absolute and relative tolerance')
    return (number(tolerance.get('absolute'), 'absolute tolerance', 1e-6, .25),
            number(tolerance.get('relative'), 'relative tolerance', 0, .5))


def _frames(frames):
    require(isinstance(frames, list) and 2 <= len(frames) <= 12, 'Require 2 to 12 measured views')
    return frames


def choose_finish(training, tolerance):
    """Choose a bounded delta on training captures only; it is not approved yet."""
    from .tech_materials import number
    budget = _budget(tolerance)
    keys = None
    summary = {}
    names, lights = set(), set()
    for frame in _frames(training):
        name, light, score, initial = _view(frame, budget)
        require(name not in names, 'Duplicate training view identifier')
        names.add(name)
        lights.add(light)
        candidates = frame.get('candidates')
        require(isinstance(candidates, dict) and 2 <= len(candidates) <= 7 and
                all(isinstance(k, str) and 1 <= len(k) <= 10 for k in candidates), 'Require 2 to 7 bounded candidates')
        if keys is None:
            keys = set(candidates)
        require(keys == set(candidates), 'Measure the same candidates in each training frame')
        for key, rgb in candidates.items():
            delta = number(float(key), 'roughness delta', -.2, .2)
            require(abs(delta) > 1e-6, 'Zero roughness delta is the initial baseline')
            summary.setdefault(delta, []).append(dict(id=name, initial=initial, candidate=score(rgb)))
    require(len(summary) == len(keys) and len(lights) >= 2, 'Distinct deltas and two training illuminations required')
    def per_delta(delta, rows):
        improvement = [r['initial']['edit_units']-r['candidate']['edit_units'] for r in rows]
        drift = max(r['candidate']['protected_change_units'] for r in rows)
        gain = sum(improvement)/len(rows)
        final = sum(r['candidate']['edit_units'] for r in rows)/len(rows)
        eligible = gain > 1 and min(improvement) >= 0 and drift <= 1 and final <= 3
        return dict(delta=delta, accepted_for_control=eligible, improvement_units=gain,
                    protected_peak_units=drift, final_edit_units=final, frames=rows)
    ranking = sorted([per_delta(d, r) for d, r in summary.items()],
                     key=lambda r: (-r['improvement_units'], abs(r['delta']), r['delta']))
    selected = next((r['delta'] for r in ranking if r['accepted_for_control']), None)
    return dict(schema='studio3d.finish-training.v1', candidate_delta=selected, tolerance=dict(tolerance),
                training_ids=sorted(names), training_lights=sorted(lights), candidates=ranking,
                status='await_control' if selected is not None else 'held')


def validate_finish(training_report, holdouts):
    """Veto or promote the frozen candidate; never retune with withheld frames."""
    from .tech_materials import number
    require(isinstance(training_report, dict) and training_report.get('schema') == 'studio3d.finish-training.v1'
            and training_report.get('status') == 'await_control', 'Require a frozen eligible training candidate')
    delta = number(training_report.get('candidate_delta'), 'roughness delta', -.2, .2)
    names, lights = set(training_report['training_ids']), set(training_report['training_lights'])
    budget = _budget(training_report['tolerance'])
    reasons, rows = [], []
    for frame in _frames(holdouts):
        name, light, score, initial = _view(frame, budget)
        require(name not in names and light not in lights, 'Use distinct withheld views and illuminations')
        require(frame.get('delta') == delta, 'Withheld capture must evaluate the frozen candidate only')
        names.add(name)
        lights.add(light)
        candidate = score(frame.get('candidate'))
        if candidate['protected_change_units'] > 1:
            reasons.append(f'{name}: protected drift exceeds repeat tolerance')
        if initial['edit_units']-candidate['edit_units'] < 0 or candidate['edit_units'] > 3:
            reasons.append(f'{name}: candidate fails withheld masked error gate')
        rows.append(dict(id=name, initial=initial, candidate=candidate))
    if sum(r['initial']['edit_units']-r['candidate']['edit_units'] for r in rows)/len(rows) <= .5:
        reasons.append('Withheld gain not beyond repeat tolerance')
    return dict(schema='studio3d.finish-control.v1', tested_delta=delta, applied_delta=0. if reasons else delta,
                status='held' if reasons else 'accepted', reasons=reasons, frames=rows)
