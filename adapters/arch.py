"""Reviewed Blender background author. Metres, right handed Z up. Inputs are data only."""
import bpy, bmesh, json, math, random, sys
from mathutils import Vector
from pathlib import Path
from math import pi, sin, cos

out = Path(sys.argv[-1]).resolve()
cfg = json.loads((out / "input.json").read_text())
random.seed(cfg["seed"])
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.unit_settings.system = 'METRIC'
scene.render.engine = 'CYCLES'
scene.cycles.samples = 5
scene.cycles.use_denoising = True
scene.cycles.seed = 11
scene.render.resolution_percentage = 100
scene.render.resolution_x, scene.render.resolution_y = 960, 540
scene.view_settings.view_transform = 'AgX'
scene.world = bpy.data.worlds.new("Coastal sky")
scene.world.color = (.4, .59, .8)
scene.world.use_nodes = True
scene.world.node_tree.nodes['Background'].inputs[0].default_value = (.46,.7,1,1)
scene.render.fps = 30
scene.frame_end = 180
scene.frame_start = 1

def material(name, rgb, rough=.72, metal=0, glow=0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    s = m.node_tree.nodes.get("Principled BSDF")
    for key, val in {"Base Color":(*rgb,1), "Metallic":metal, "Roughness":rough,
                     "Emission Color":(*rgb,1), "Emission Strength":glow}.items():
        s.inputs[key].default_value = val
    return m

slate = material("Basalt", (.063,.115,.15), .52)
brass = material("Burnished brass", (.82,.41,.105), .29,.73)
teal = material("Verdigris", (.025,.29,.3), .48,.27)
opal = material("Core", (.23,.94,.86), .21, .08, 2)
tiles = [material("Sandstone %d"%i,(.49*k,.32*k,.19*k)) for i,k in enumerate((1,.85,1.18,.93))]
sea = material("Lagoon", (.018,.17,.22),.28,.24)
rock = material("Headlands", (.075,.164,.193))
clay = material("Ochre", (.65,.21,.066))
R = cfg["radius_m"]
H = cfg["spring_m"]
gap = cfg["gap_m"]
def finish(name, mat, width=0):
    obj = bpy.context.object
    obj.name = name
    obj.data.materials.append(mat)
    if width:
        mod = obj.modifiers.new("Cut arris","BEVEL")
        mod.width, mod.segments, mod.harden_normals = width, 3, True
        obj.modifiers.new("Face normals","WEIGHTED_NORMAL")
    return obj

def box(name, p, dims, mat, w=.02):
    bpy.ops.mesh.primitive_cube_add(size=1,location=p)
    obj = bpy.context.object
    obj.dimensions = dims
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    return finish(name,mat,w)

def band(name, x, y, h, r, outer, a, b, depth, mat, w=.009):
    verts = [(x+t*cos(u),y+d,h+t*sin(u)) for d in (-depth/2,depth/2)
             for u,t in ((a,r),(a,outer),(b,outer),(b,r))]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts,[],[(0,1,2,3),(7,6,5,4)]+[(i,i+4,(i+1)%4+4,(i+1)%4) for i in range(4)])
    obj = bpy.data.objects.new(name,mesh)
    scene.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.origin_set(type='ORIGIN_GEOMETRY',center='BOUNDS')
    bpy.ops.object.select_all(action='DESELECT')
    bpy.context.view_layer.objects.active = obj
    return finish(name,mat,w)

def ring(name, p, r, tube, mat):
    bpy.ops.mesh.primitive_torus_add(major_radius=r,minor_radius=tube,major_segments=64,minor_segments=8,
                                   location=p,rotation=(pi/2,0,0))
    return finish(name,mat)

for side in (-1,1):
    x = side*(R+.32)
    for i in range(6):
        z = (i+.5)*H/6
        box("Pier",(x,0,z),(.635,.94,H/6-.008),random.choice(tiles))
        box("Inlay",(x,-.478,z),(.085,.04,H/6-.009),teal,.008)
    for h,w,d,m in ((.14,.92,.28,slate),(.31,.79,.065,brass),(H-.12,.81,.15,slate),(H-.02,.9,.056,brass)):
        box("Capital",(x,0,h),(w,1.18,d),m,.012)
    for i in range(4):
        box("Wing",(x+side*(.86+i*.83),0,.21),(.81,1.15,.42),slate)
        box("Cap",(x+side*(.86+i*.83),0,.46),(.83,1.18,.08),tiles[1])
    for y in (-3.6,2.8):
        box("Beacon",(x,y,.4),(.45,.45,.8),slate)
        box("Lens",(x,y,.86),(.37,.37,.13),opal)
        box("Crown",(x,y,.97),(.49,.49,.08),brass)
for i in range(19):
    a,b = i*pi/19+.002,(i+1)*pi/19-.002
    key = i==9
    band("Vault",0,0,H,R-(.1 if key else 0),R+(.84 if key else .64),a,b,
         1.14 if key else .96,teal if key else tiles[i%4],.016)
    band("Archivolt",0,-.505,H,R+.46,R+.53,a,b,.082,brass)
    band("Reveal",0,-.5,H,R+.025,R+.13,a,b,.065,teal)
ring("Seal",(0,-.59,H+R+.28),.11,.025,brass)
for name,y,dy,z in [("approach",-3,4,0),("landing",0,2,gap),("exit",3,4,0)]:
    box(name,(0,y,z-.18),(2*R+1.85,dy,.36),slate,.003)
    for side in (-1,1):
        for dx,width,m in ((-.34,.036,brass),(-.19,.074,teal),(.68,.29,tiles[1])):
            box("Border",(side*(R+dx),y,z+.002),(width,dy,.004),m,.001)
        for i in range(round(dy)):
            box("Paver",(side*(R+.22),y-dy/2+i+.5,z+.008),(.51,.98,.016),tiles[3],.004)
for i in range(24):
    u = 2*pi*i/24
    band("Compass",0,0,0,.72,.78,u+.01,u+pi/12-.01,.008,brass,.001)
    obj = bpy.context.object
    obj.location = (obj.location.x,-obj.location.z,gap+.005)
    obj.rotation_euler.x = pi/2
box("Water",(0,3,-.96),(140,140,.16),sea,0)
for i in range(55):
    a=random.uniform(-1.84,1.84)
    d=random.uniform(11,25)
    x,y=d*sin(a),d*cos(a)
    if abs(x+.30*y)<2.5: continue
    z=random.uniform(1.2,7)*(.35+abs(sin(a)))
    bpy.ops.mesh.primitive_cone_add(vertices=random.randint(5,9),radius1=random.uniform(1,3),
        radius2=random.uniform(.32,1),depth=z,location=(x,y,z/2-1.1))
    obj=finish("Spire",random.choice((rock,rock,rock,clay)),.045)
    obj.rotation_euler.y = random.uniform(-.22,.22)
for i in range(110):
    box("Glint",(random.uniform(-13,13),random.uniform(-6,18),-.87),
        (random.uniform(.1,1.15),.025,.016),teal,0)
for i in range(3):
    obj = ring("Orbit",(0,1.65,1.92),.46+.145*i,.028,brass if i!=1 else teal)
    obj.rotation_euler.z=i*.63
bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2,radius=.235,location=(0,1.65,1.92))
finish("heart",opal)

def aim(obj,target):
    obj.rotation_euler = (Vector(target)-obj.location).to_track_quat('-Z','Y').to_euler()
bpy.ops.object.light_add(type='SUN', location=(-5,-5,8))
sun=bpy.context.object
sun.data.energy=3.8
sun.data.color=(1,.79,.56)
sun.data.angle=.09
aim(sun,(0,0,0))
bpy.ops.object.camera_add(location=cfg['camera'])
scene.camera=bpy.context.object
scene.camera.data.lens=cfg['lens_mm']
aim(scene.camera,(0,0,2))
bpy.context.view_layer.update()
deps=bpy.context.evaluated_depsgraph_get()
bounds={}
bad=[]; faces=0
for obj in scene.objects:
    if obj.type!='MESH': continue
    ev=obj.evaluated_get(deps)
    bm=bmesh.new()
    bm.from_mesh(ev.data)
    faces+=len(bm.faces)
    if any(not e.is_manifold for e in bm.edges) or any(f.calc_area()<1e-11 for f in bm.faces):
        bad.append(obj.name)
    bm.free()
    if obj.name in ('approach','landing','exit') or obj.name.startswith(('Vault','Pier')):
        vs=[ev.matrix_world @ v.co for v in ev.data.vertices]
        bounds[obj.name]=[[fn(v[i] for v in vs) for i in range(3)] for fn in (min,max)]
(out/'geometry.json').write_text(json.dumps(dict(bounds=bounds,invalid=bad,faces=faces,
    version=bpy.app.version_string,units="m",up="Z"),indent=2))
bpy.ops.wm.save_as_mainfile(filepath=str(out/'gate.blend'),compress=True)
bpy.ops.export_scene.gltf(filepath=str(out/'gate.glb'),export_format='GLB',export_apply=True,
    export_yup=True,export_cameras=True,export_lights=False,export_animations=False)
if cfg.get("cycles"):
    scene.render.filepath=str(out/'cycles.png')
    bpy.ops.render.render(write_still=True)
