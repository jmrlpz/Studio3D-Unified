"""Reopen both editable scenes with scripts disabled and check paired invariants."""
from pathlib import Path
import bpy, bmesh, sys, statistics, json

p=Path(sys.argv[sys.argv.index('--')+1]);result={}
for arm in ('before','after'):
    bpy.ops.wm.open_mainfile(filepath=str(p/(arm+'.blend')),load_ui=False,use_scripts=False)
    s=bpy.context.scene
    m=json.loads((p/(arm+'.json')).read_text())
    rows=[]
    for ob in s.objects:
        if not ob.name.startswith('Course '):continue
        bm=bmesh.new();bm.from_mesh(ob.data)
        assert not any(not e.is_manifold or not e.is_contiguous for e in bm.edges),ob.name
        assert bm.calc_volume(signed=True)>0,ob.name
        bm.free()
        zs=[v.co.z for v in ob.data.vertices]
        rows.append(max(zs)-min(zs))
    assert len(rows)==m['boards']
    assert all(x>.28 for x in rows)
    courses=m['courses']
    gaps=[b['z0_m']-a['z0_m'] for a,b in zip(courses,courses[1:])]
    st=m['adjacent_course_joint_distance_m']
    two=[min(abs(a-b) for b in b_row['joint_x_m']) for a_row,b_row in zip(courses,courses[2:]) for a in a_row['joint_x_m']]
    result[arm]={
        'boards':len(rows),'all_boards_closed_consistently_wound_positive':True,
        'min_board_height_m':min(rows),'max_board_height_m':max(rows),
        'exposure_course_spacing_m':[min(gaps),max(gaps)],
        'minimum_nominal_lap_m':min(rows)-max(gaps),
        'median_neighbor_course_joint_offset_m':statistics.median(st),
        'adjacent_joints_within_20mm':sum(x<.020 for x in st),
        'two_courses_away_joint_alignment_within_8mm': [sum(x<.008 for x in two),len(two)],
        'sampled_seat_delta_m':m['seat_delta_from_previous_face_m'],
        'fixed':{
            'cameras':[(o.name,tuple(o.location),tuple(o.rotation_euler),o.data.lens)
                       for o in s.objects if o.type=='CAMERA'],
            'lights':[(o.name,tuple(o.location),tuple(o.rotation_euler),o.data.energy,o.data.size)
                      for o in s.objects if o.type=='LIGHT'],
            'render':[s.render.engine,s.cycles.samples,s.cycles.use_denoising,s.cycles.device,
                      s.render.resolution_x,s.render.resolution_y,s.view_settings.view_transform,s.view_settings.exposure]}}
assert result['before']['fixed']==result['after']['fixed']
result['settings_equal']=True
(p/'reopen.json').write_text(json.dumps(result,indent=2))
for arm in ('before','after'):
    print(arm,{k:v for k,v in result[arm].items() if k not in ('fixed','sampled_seat_delta_m')})
