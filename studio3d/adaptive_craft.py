"""Develop the bounded bench-stand diagnostic using the existing Scene.v1 contract.

Scene.v1 stays the editable source. This probe only measures flat faces of
axis-aligned boxes; it does not certify arbitrary meshes or judge appearance.
"""
from .base import stamp
from .contracts import record, validate
from .tech_support import measure_footprint


def _box(asset_id, center, size, bevel, color, roughness, metallic):
    return dict(id=asset_id, shape='box', center_m=center, size_m=size,
                rotation_deg=[0, 0, 0], bevel_m=bevel, color=color,
                roughness=roughness, metallic=metallic, glow=0)


def _bench_stand():
    # Base top is 16 mm, upright bottom is 19 mm. Deliberate diagnostic defect.
    return record(
        'Scene', units='m', eye_m=[.225, -.340, .185], look_m=[0., 0., .037],
        alternate_m=[-.240, -.290, .145], key_m=[-.155, -.175, .260],
        lens_mm=48, sky=[.17, .20, .23], selected_1080=False,
        objects=[
            _box('stage', [0, 0, -.005], [.200, .140, .010], .0005,
                 [.17, .18, .19], .80, 0),
            _box('base', [0, 0, .008], [.120, .070, .016], .0009,
                 [.074, .036, .018], .46, 0),
            _box('upright', [0, 0, .064], [.018, .014, .090], 0,
                 [.76, .52, .22], .34, 1),
        ],
        protect=['base', 'stage'],
        contacts=[dict(above='upright', below='base', tolerance_m=.0002)],
    )


def _flat_face(row, top):
    if row['shape'] != 'box' or row['rotation_deg'] != [0, 0, 0]:
        raise ValueError('This probe needs unrotated box faces.')
    bevel = row['bevel_m']
    if bevel >= min(row['size_m']) / 2:
        raise ValueError('No verified planar footprint with this bevel.')
    x, y, z = row['center_m']
    a, b, c = (v / 2 for v in row['size_m'])
    # The rectangular support excludes the bevel bands.
    a -= bevel
    b -= bevel
    z += c if top else -c
    return [(x-a, y-b, z), (x+a, y-b, z), (x+a, y+b, z), (x-a, y+b, z)]


def measure_contact(scene: dict, above: str = 'upright', below: str = 'base') -> dict:
    """Read the signed extrema and coverage for one declared Scene.v1 joint."""
    validate('Scene', scene)
    obs = dict(kind='contact', status='unsupported', above=above, below=below,
               evaluated_scene_sha256=stamp(scene), coverage=None,
               min_gap_m=None, max_gap_m=None, abs_residual_m=None,
               footprint_m2=None, tolerance_m=None, contact_pass=None,
               backend='scene_v1_planar_box', basis='analytic_source_geometry')
    objects = {item['id']: item for item in scene['objects']}
    contacts = [p for p in scene['contacts'] if p['above'] == above and p['below'] == below]
    if (len(objects) != len(scene['objects']) or len(contacts) != 1
            or above == below or above not in objects or below not in objects):
        return dict(obs, reason='Need unique objects and one declared contact pair.')
    obs['tolerance_m'] = contacts[0]['tolerance_m']
    try:
        foot = _flat_face(objects[above], top=False)
        a, b, c, d = _flat_face(objects[below], top=True)
        result = measure_footprint(foot, [(a, b, c), (a, c, d)])
    except ValueError as exc:
        return dict(obs, reason=str(exc))
    lo, hi = result['min_gap_m'], result['max_gap_m']
    residual = None if lo is None or hi is None else max(abs(lo), abs(hi))
    return dict(obs, **{k: result[k] for k in (
                    'missing_m2', 'triangle_pieces', 'min_gap_witness', 'max_gap_witness')},
                status='measured', coverage=result['coverage'],
                min_gap_m=lo, max_gap_m=hi, abs_residual_m=residual,
                footprint_m2=result['footprint_m2'],
                contact_pass=(result['coverage'] == 'complete' and residual is not None
                              and residual <= obs['tolerance_m']))


def build(plan: dict) -> dict:
    """Follow a supported plan route, without extending it to unrelated shapes."""
    route = plan.get('route', {})
    if not isinstance(route, dict) or route.get('kind') != 'bench_stand':
        return dict(status='not_supported', scene=None, observations=[],
                    reason='No matching bounded craft route; preserve the plan for native authoring.')
    scene = _bench_stand()
    return dict(
        status='built', scene=scene, observations=[measure_contact(scene)],
        reason='Editable bench blockout with a deliberate 3 mm contact defect for diagnosis.',
        coordinate_system='right-handed Z-up, metres; glTF export converts to Y-up',
        limitations=[
            'Analytic source geometry only, not evaluated native meshes.',
            'Uniform PBR starting values suggest brass and dark timber; no brushing or wood grain.',
            'The requested flush joint is not fulfilled by this diagnostic baseline.',
        ],
    )
