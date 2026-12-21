"""Generate a non-benchmark calibration pair. Run under Blender with -- OUTPUT."""
import bpy, json, sys, math
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'plugins/studio3d-workshop/skills/photorealism/scripts'))
import studio
dest=Path(sys.argv[-1]).resolve()
dest.mkdir(parents=True,exist_ok=False)
for altered in (False, True):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    scene.unit_settings.system='METRIC'
    scene.world=bpy.data.worlds.new("Studio")
    scene.world.color=(.12,.12,.12)
    profile=[(0,0),(.024,0),(.028,0),(.029,.003),(.029,.007),(.039,.019),
             (.046,.044),(.04,.066),(.024,.08),(.016,.099),(.015,.115),(.018,.121),
             (.017,.124),(.012,.124),(.011,.118),(.012,.098),(.019,.078),(.035,.064),
             (.041,.044),(.035,.022),(.024,.01),(0,.01)]
    o=studio.form('Turned body',profile,segments=64,asymmetry=.022,lobes=7,subdiv=1)
    if altered:
        for v in o.data.vertices:
            z=v.co.z/.124
            r=math.exp(-((z-.38)/.18)**2)
            v.co.x=v.co.x*(1-.13*r)+.003*r
            v.co.y=v.co.y*(1-.13*r)-.0018*r
    mat=studio.material('ceramic',color=(.035,.19,.22),roughness=.47 if altered else .26,
                        spacing=.0035 if altered else .00265,relief=.000045,name='Kiln glaze')
    o.data.materials.append(mat)
    studio.area('Softbox',(-.22,-.17,.29),(0,0,.06),3.3,.09,height=.22)
    studio.area('Strip',(.17,.11,.16),(0,0,.06),1.8,.04,color=(1,.81,.59),height=.18)
    for cam_name,angle in zip(('Front','Side','Check'),(0,90,38)):
        a=math.radians(angle)
        cam=studio.camera((.45*math.sin(a),-.45*math.cos(a),.062),(0,0,.062))
        cam.name=cam_name
        cam.data.type='ORTHO'
        cam.data.ortho_scale=.161
    scene.camera=scene.objects['Front']
    scene.render.resolution_x=scene.render.resolution_y=800
    scene.render.resolution_percentage=100
    scene.render.engine='CYCLES'
    scene.cycles.samples=64
    bpy.context.view_layer.update()
    bpy.ops.wm.save_as_mainfile(filepath=str(dest/('input.blend' if altered else 'target.blend')),compress=True)
base=dict(object='Turned body',cameras=['Front','Side'],width=272,samples=8)
def save(name,data):(dest/name).write_text(json.dumps(data,indent=2))
save('capture.json',dict(base,source='target.blend',cameras=['Front','Side','Check']))
save('solve.json',dict(base,source='input.blend',references=['target/trial-00/view-0.png','target/trial-00/view-1.png'],
                       controls={'Check':'target/trial-00/view-2.png'},region=[.035,.8],
                       profile_steps=2,roughness_steps=4,frequency_steps=2))
