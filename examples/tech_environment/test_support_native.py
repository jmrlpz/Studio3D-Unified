"""Native regression for rigid seating, interior ridge refusal and foundation closure."""
import argparse
import json
from pathlib import Path
import sys
import bpy
repo=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(repo))
from studio3d.tech_support import (
    audit_graded_bed, correct_graded_bed, audit_planar_support, correct_planar_support,
)
p=argparse.ArgumentParser()
p.add_argument('--out',required=True,type=Path)
args=p.parse_args(sys.argv[sys.argv.index('--')+1:])
args.out.mkdir(parents=True,exist_ok=False)
bpy.ops.wm.read_factory_settings(use_empty=True)

def mesh(name, verts, faces):
    m=bpy.data.meshes.new(name)
    m.from_pydata(verts,[],faces)
    m.update()
    o=bpy.data.objects.new(name,m)
    bpy.context.scene.collection.objects.link(o)
    return o

bpy.ops.mesh.primitive_cube_add(size=1,location=(0,.015,-.68))
plinth=bpy.context.object
plinth.name='Walnut garden box'
plinth.dimensions=(3.19,2.23,.20)
bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
b=plinth.modifiers.new('Evaluated milled edge','BEVEL')
b.width=.036
b.segments=3
soil=mesh('Terrace soil',[(x,y,-.56+.028*x+.046*y)
          for x,y in [(-1.55,-1.05),(1.55,-1.05),(1.55,1.08),(-1.55,1.08)]],[(0,1,2,3)])
brass=mesh('Front brass reveal',[(0,0,-.4),(1,0,-.4),(1,0,-.5)],[(0,1,2)])
bpy.context.view_layer.update()
unchanged=tuple(tuple(v.co) for v in soil.data.vertices)
old=tuple(plinth.location)
try:
    correct_graded_bed(soil,plinth,{'max_lower_m':.01},attached=(brass,))
except ValueError as e:
    assert 'exceeds limit' in str(e)
else:
    raise AssertionError('Excessive lowering must refuse')
assert tuple(plinth.location)==old and len(soil.data.vertices)==4
report=correct_graded_bed(soil,plinth,{},attached=(brass,))
assert report['before']['classification']=='exposed_plinth'
assert report['after']['classification']=='supported_with_intentional_embed'
assert abs(report['before']['cover']['min_gap_m']+.0717)<.000001
assert abs(report['after']['soil_base']['min_gap_m']-.001)<.000001
assert report['after']['plinth_exposed_m2']==0
assert unchanged==tuple(tuple(v.co) for v in soil.data.vertices[:4])
assert abs(brass.location.z-report['translation_z_m'])<.000001

# Alternate native test: a center + corner placement check would pass while
# an off-center feature at (-.6,-.6) penetrates the foot by 100 mm.
axis=[-1.,-.6,-.4,0.,1.]
verts=[(x+4,y,.1 if x==-.6 and y==-.6 else 0.) for y in axis for x in axis]
faces=[(s,s+1,s+6,s+5) for j in range(4) for i in range(4) for s in (j*5+i,)]
ridge=mesh('Off center ridge',verts,faces)
foot=mesh('Rigid foot',[(3,-1,0),(5,-1,0),(5,1,0),(3,1,0)],[(0,1,2,3)])
bpy.context.view_layer.update()
policy={'base_vertices':[0,1,2,3],'max_translation_m':.2}
risk=audit_planar_support(ridge,foot,policy)
assert risk['classification']=='penetration' and risk['min_gap_witness']['location']=='interior'
assert risk['corner_gaps_m']==[0]*4 and risk['centroid_gap_m']==0
try:
    correct_planar_support(ridge,foot,policy)
except ValueError as e:
    assert 'leave unsupported' in str(e)
else:
    raise AssertionError('Rigid feet may not float after correction')
assert foot.location.z==0

flat=mesh('Flat control',[(3,-1,0),(5,-1,0),(5,1,0),(3,1,0)],[(0,1,2,3)])
foot.location.z=.04
bpy.context.view_layer.update()
seat=correct_planar_support(flat,foot,policy)
assert seat['before']['classification']=='floating' and seat['after']['classification']=='within_tolerance'
assert abs(foot.location.z)<.000001
result=bpy.ops.wm.save_as_mainfile(filepath=str((args.out/'regression.blend').resolve()),compress=True)
assert 'FINISHED' in result
result={'foundation':report,'rigid_ridge_refused':risk,'flat_rigid_drop':seat,
        'original_top_vertices_preserved':len(unchanged)}
(args.out/'report.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n',encoding='utf8')
print('Native support controls passed')
