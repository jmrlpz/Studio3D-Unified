"""Whole-sole coverage and shared vertical feasibility for an evaluated rigid assembly."""
from __future__ import annotations

from .tech_support import (
    NATIVE_MARGIN, _area, _check, _footprint, _intersection, _movement_allowed,
    _positive_intersection, _world_triangles, _xy_bounds, measure_footprint,
)

DEFAULTS = {
    'max_air_m': .003, 'max_embed_m': .0005, 'contact_band_m': .0015,
    'min_contact_fraction': .7, 'max_translation_m': .05,
}


def _policy(spec):
    _check(isinstance(spec,dict) and set(spec)<=set(DEFAULTS),'Unexpected pad policy keys')
    cfg={**DEFAULTS,**spec}
    for k,v in cfg.items():
        _check(type(v) in (int,float) and 0<=v<=1,f'Invalid {k}')
    _check(cfg['max_air_m']>0 and 0<cfg['contact_band_m']<=cfg['max_air_m']
           and 0<cfg['min_contact_fraction']<=1,'Invalid contact or air thresholds')
    return cfg


def _footprints(pads):
    _check(isinstance(pads,dict) and 2<=len(pads)<=12,'Specify 2..12 named load-bearing pads')
    compiled={}
    for name,foot in sorted(pads.items(),key=lambda p:str(p[0])):
        _check(isinstance(name,str) and 1<=len(name)<=60,'Use short named pads')
        _check(3<=len(foot)<=24,'Specify 3..24 ordered vertices per pad')
        poly,_,_=_footprint(foot)
        xy=[p[:2] for p in poly]
        _check(not any(_area(_intersection(xy,q))>1e-9 for _,q in compiled.values()),
               'Load-bearing pads must not overlap in plan')
        compiled[name]=poly,xy
    return compiled


def _audit_at(compiled, relevant, cfg, delta):
    rows={}
    lo,hi=(-cfg['max_embed_m'],cfg['max_air_m'])
    near=cfg['contact_band_m']
    for name,(poly,_) in compiled.items():
        footprint=[(x,y,z+delta) for x,y,z in poly]
        # Area of gaps between the penetration limit and near-contact limit.
        # Include numerical tolerance so points exactly at a native cut are stable.
        near_hit=measure_footprint(footprint,relevant[name],threshold_m=near+NATIVE_MARGIN)
        deep=measure_footprint(footprint,relevant[name],threshold_m=lo-NATIVE_MARGIN)
        complete=near_hit['coverage']=='complete'
        contact_fraction=None
        if complete:
            contact_fraction=max(0.,min(1.,(near_hit['below_threshold_m2']-deep['below_threshold_m2'])
                                      / near_hit['footprint_m2']))
        a,b=near_hit['min_gap_m'],near_hit['max_gap_m']
        acceptable=complete and a>=lo-NATIVE_MARGIN and b<=hi+NATIVE_MARGIN and (
            contact_fraction>=cfg['min_contact_fraction']-1e-9)
        rows[name]={**near_hit,'out_of_band_overlap_m2':deep['below_threshold_m2'],
                    'near_contact_fraction':contact_fraction,'passes':bool(acceptable)}
    return rows


def plan_contact_pads(pads, triangles, policy):
    """Compute pad-wise area now and a single admissible Z height, with no mutation."""
    cfg=_policy(policy)
    compiled=_footprints(pads)
    boxes={n:_xy_bounds(poly) for n,(poly,_) in compiled.items()}
    relevant={n:[] for n in boxes}
    for i,t in enumerate(triangles):
        _check(i<1_000_000,'Terrain scan budget exceeded')
        tbox=_xy_bounds(t)
        for n,box in boxes.items():
            if _positive_intersection(box,tbox):
                _check(len(relevant[n])<4096,'Pad support budget exceeded; simplify terrain locally')
                relevant[n].append(t)
    rows=_audit_at(compiled,relevant,cfg,0.)
    complete=all(r['coverage']=='complete' for r in rows.values())
    available_min=[r['min_gap_m'] for r in rows.values() if r['min_gap_m'] is not None]
    candidate={'status':'refused','translation_z_m':None}
    if not complete:
        candidate['reason']='incomplete_or_layered_pad_support'
    else:
        lower,lower_name=max((-cfg['max_embed_m']-r['min_gap_m'],n) for n,r in rows.items())
        upper,upper_name=min((cfg['max_air_m']-r['max_gap_m'],n) for n,r in rows.items())
        candidate.update(shared_window_m=[lower,upper],
                         penetration_limit_pad=lower_name,air_gap_limit_pad=upper_name)
        if all(r['passes'] for r in rows.values()):
            candidate.update(status='not_needed',translation_z_m=0.)
        elif lower>upper+NATIVE_MARGIN:
            candidate['reason']='conflicting_pad_heights'
        elif max(lower,-cfg['max_translation_m'])>min(upper,cfg['max_translation_m'])+NATIVE_MARGIN:
            candidate['reason']='shared_motion_exceeds_limit'
        else:
            low=max(lower,-cfg['max_translation_m'])
            high=min(upper,cfg['max_translation_m'])
            no_penetration=max(-r['min_gap_m'] for r in rows.values())
            # Aim for zero penetration, then try the lowest allowed height
            # if an individual pad's near-contact area is still too small.
            options=[min(high,max(low,no_penetration)),low]
            for t in options:
                planned=_audit_at(compiled,relevant,cfg,t)
                if all(r['passes'] for r in planned.values()):
                    candidate.update(status='ready',translation_z_m=t,expected_pads=planned)
                    break
            else:
                candidate['reason']='insufficient_near_contact_area'
    return {'policy':cfg,'pads':rows,'global_minimum_gap_m':min(available_min,default=None),
            'all_pads_pass':all(r['passes'] for r in rows.values()),'candidate':candidate}


def audit_contact_pads(terrain, subject, pad_vertices, policy):
    """Read current-frame evaluated pad indices; caller must verify they name actual soles."""
    import bpy
    _check(terrain!=subject and terrain.type==subject.type=='MESH','Use distinct mesh objects')
    _check(abs(bpy.context.scene.unit_settings.scale_length-1.)<1e-8,'Use one metre per Blender unit')
    evaluated=subject.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh=evaluated.to_mesh()
    try:
        _check(len(mesh.vertices)<=500000,'Evaluated subject vertex budget exceeded')
        _check(isinstance(pad_vertices,dict) and 2<=len(pad_vertices)<=12,'Specify 2..12 named pads')
        world=evaluated.matrix_world
        pads={}
        for name,ids in pad_vertices.items():
            _check(isinstance(ids,(list,tuple)) and 3<=len(ids)<=24 and len(set(ids))==len(ids)
                   and all(type(i) is int and 0<=i<len(mesh.vertices) for i in ids),
                   'Invalid selected evaluated pad vertex indices')
            pads[name]=[tuple(world@mesh.vertices[i].co) for i in ids]
        report=plan_contact_pads(pads,_world_triangles(terrain),policy)
        report.update(subject=subject.name,terrain=terrain.name,evaluated_subject_vertices=len(mesh.vertices),
                      subject_raw_vertices=len(subject.data.vertices),blender_version=bpy.app.version_string,
                      frame=bpy.context.scene.frame_current,length_unit='m')
        return report
    finally:
        evaluated.to_mesh_clear()


def correct_contact_pads(terrain, subject, pad_vertices, policy):
    """Move in Z only; leave source untouched on refusals and rollback failed native checks."""
    import bpy
    before=audit_contact_pads(terrain,subject,pad_vertices,policy)
    proposed=before['candidate']
    if proposed['status']!='ready':
        return {'correction':proposed['status'],'before':before,'after':before,'translation_z_m':0.}
    _movement_allowed((subject,))
    prev=subject.matrix_world.copy()
    try:
        subject.location.z+=proposed['translation_z_m']
        bpy.context.view_layer.update()
        after=audit_contact_pads(terrain,subject,pad_vertices,policy)
        _check(after['all_pads_pass'],'Native reevaluation failed contact policy; restored starting pose')
    except Exception:
        subject.matrix_world=prev
        bpy.context.view_layer.update()
        raise
    return {'correction':'seated','before':before,'after':after,
            'translation_z_m':proposed['translation_z_m']}
