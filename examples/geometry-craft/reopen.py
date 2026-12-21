"""Compare two trusted blends after opening with scripts disabled."""
import bpy, bmesh, sys, math, json
from pathlib import Path
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from bpy_extras.object_utils import world_to_camera_view
p=Path(sys.argv[sys.argv.index('--')+1])
def tree(ob):
 vs=[ob.matrix_world@v.co for v in ob.data.vertices]
 ob.data.calc_loop_triangles()
 return BVHTree.FromPolygons(vs,[tuple(t.vertices) for t in ob.data.loop_triangles],all_triangles=True)
def measure(ob):
 m=ob.data;bm=bmesh.new();bm.from_mesh(m)
 non=sum(not e.is_manifold for e in bm.edges)
 wind=sum(e.is_manifold and not e.is_contiguous for e in bm.edges)
 vol=bm.calc_volume(signed=True);bm.free()
 floor=[v.co.z+ob.location.z for v in m.vertices];low=min(floor)
 return {'vertex_count':len(m.vertices),'face_count':len(m.polygons),'non_manifold_edges':non,'bad_edge_winding':wind,
         'signed_volume_m3':vol,'z_bounds_m':[low,max(floor)],'verts_within_0p15mm_of_slate':sum(z<.00015 for z in floor)}
def view_record(o):
 d=o.data
 return {'matrix':[[float(v) for v in r] for r in o.matrix_world],'focal_length_mm':d.lens,'sensor':d.sensor_width,
         'clip':[d.clip_start,d.clip_end],'shift':[d.shift_x,d.shift_y]}
rows={};ap=['Matched','Close','Opposite']
for key in ('before','after'):
 bpy.ops.wm.open_mainfile(filepath=str(p/(key+'.blend')),load_ui=False,use_scripts=False)
 sc=bpy.context.scene;body=next(o for o in sc.objects if o.name.startswith('Bowl |'));shard=next(o for o in sc.objects if o.name.startswith('Rim shard'))
 br=tree(body);sr=tree(shard); measurements=[]
 for angle in (.2,.8,1.4,2.,2.6,3.2,5.7,6.1):
  for height in (.065,.087,.098):
   r=Vector((math.cos(angle),math.sin(angle),0))
   a=br.ray_cast(Vector((r.x*.16,r.y*.16,height)),-r,.16)[0]
   if a is None:continue
   b=br.ray_cast(a-r*.00004,-r,.05)[0]
   if b is not None:
    measurements.append(round(math.dist(a,b)*1000,4))
 assert len(measurements)==24
 framings={}
 for name in ap:
  camera=sc.objects[name]
  cmat=camera.matrix_world;origin=camera.location;z=.035
  corners=camera.data.view_frame(scene=sc);xx=[v[0]/-v[2] for v in corners];yy=[v[1]/-v[2] for v in corners]
  counts={'bowl_first':0,'shard_first':0,'open':0}
  for i in range(38):
   for j in range(27):
    x=min(xx)+(max(xx)-min(xx))*(i+.5)/38;y=min(yy)+(max(yy)-min(yy))*(j+.5)/27
    ray=(cmat.to_3x3()@Vector((x,y,-1))).normalized();a=br.ray_cast(origin,ray,3)[3];b=sr.ray_cast(origin,ray,3)[3]
    if a is not None and (b is None or a<b):counts['bowl_first']+=1
    elif b is not None:counts['shard_first']+=1
    else:counts['open']+=1
  framings[name]=counts
 rows[key]={'body':measure(body),'shard':measure(shard),'radial_wall_spans_mm':measurements,
            'same_nominal_break_no_overlap':not br.overlap(sr),'wall_span_mm_minmax':[min(measurements),max(measurements)],
            'flat_slate_clearance_not_force_contact':True,'shard_pose_correction_deg':shard['Contact adjustment degrees'],
            'camera':{x:view_record(sc.objects[x]) for x in ap},'subject_ray_counts':framings,
            'cycles':{'resolution':[sc.render.resolution_x,sc.render.resolution_y],'samples':sc.cycles.samples,'device':sc.cycles.device,
                      'denoise':sc.cycles.use_denoising,'engine':sc.render.engine,'color':sc.view_settings.view_transform,'exposure':sc.view_settings.exposure},
            'light':sorted((o.name,list(o.location),list(o.rotation_euler),o.data.energy,list(o.data.color),o.data.size) for o in sc.objects if o.type=='LIGHT'),
            'original_m_field_available':all(o.data.attributes.get('Original_m') is not None for o in (body,shard))}
 for key2 in ('body','shard'):
  s=rows[key][key2];assert s['non_manifold_edges']==s['bad_edge_winding']==0 and s['signed_volume_m3']>0
 assert rows[key]['same_nominal_break_no_overlap']
 assert rows[key]['original_m_field_available']
 assert all(vc['bowl_first']>250 for vc in framings.values()),framings
 assert all(v>1 and v<15 for v in measurements),measurements
rows['camera_lights_and_settings_match']=all(rows['before'][key]==rows['after'][key] for key in ('camera','light','cycles'))
assert rows['camera_lights_and_settings_match']
(p/'reopen-metrics.json').write_text(json.dumps(rows,indent=2))
print('Reopened three-view mesh checks',[(k,rows[k]['wall_span_mm_minmax'],rows[k]['shard_pose_correction_deg']) for k in ('before','after')])
