"""Build only from bounded numeric sections. Never load an input Blender project."""
import sys
from math import cos, sin, tau
from pathlib import Path
import bpy
import bmesh
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from studio3d.shellcraft import angular_shell
from studio3d.base import read, write, require

folder,task = sys.argv[sys.argv.index('--')+1:]
folder = Path(folder)
data = read(folder/'observations.json')
H = data['height_m']
rows = data['rings']
N = len(rows)-1
name = 'Observed profile'
floor = 3
wall = min(.011,min(min(r[1:3]) for r in rows)*.28)


def shell():
    # Inner wall begins at a sampled height. Reuse the exact corresponding
    # outer sections to avoid cutting through a concave shoulder.
    def sample(angle,i,offset):
        z,rx,ry,x,y = rows[i]
        return (H*(x+(rx-offset)*cos(angle)),H*(y+(ry-offset)*sin(angle)),H*z)
    def outer(a,u):
        return sample(a,round(u*N),0)
    def inner(a,u):
        # Subdivide the last few sections rather than skipping any profile break.
        t = u*N
        if t<=N-2*floor:
            return sample(a,floor+round(t),wall)
        t = N-floor+(round(t)-N+2*floor)*.5
        i = int(t)
        return tuple(Vector(sample(a,i,wall)).lerp(Vector(sample(a,min(N,i+1),wall)),t-i))
    def center(i):
        z,_,_,x,y = rows[i]
        return (H*x,H*y,H*z)
    return angular_shell([tau*i/96 for i in range(96)],N,outer,inner,lambda a:0,lambda a:1,
                         periodic=True,axis_floor=(center(0),center(floor)),rim_steps=4,
                         section=lambda a,u,f,top,p:(p[0],p[1],p[2]+H*wall*.16*4*f*(1-f)))


def aim(obj,position):
    obj.location = Vector(position)*H
    obj.rotation_euler = (Vector((0,0,.49*H))-obj.location).to_track_quat('-Z','Y').to_euler()


def build():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    verts,faces,_ = shell()
    mesh = bpy.data.meshes.new('Rings and inner wall')
    mesh.from_pydata(verts,[],faces)
    require(not mesh.validate(),'Invalid surface')
    mesh.update()
    obj = bpy.data.objects.new(name,mesh)
    s.collection.objects.link(obj)
    for f in mesh.polygons:
        f.use_smooth = len(f.vertices)==4
    obj['inference'] = 'Open mouth, elliptical sections, invented interior and glaze. Inspect overlay.'
    obj['radial_wall_m'] = wall*H
    mat = bpy.data.materials.new('Neutral glaze study')
    mat.use_nodes = True
    shader = mat.node_tree.nodes.get('Principled BSDF')
    shader.inputs['Base Color'].default_value = (.67,.58,.44,1)
    shader.inputs['Roughness'].default_value = .28
    shader.inputs['Coat Weight'].default_value = .18
    shader.inputs['Coat Roughness'].default_value = .17
    mesh.materials.append(mat)
    bpy.ops.mesh.primitive_plane_add(size=200*H)
    ground = bpy.context.object
    ground.name = 'Sweep'
    base = bpy.data.materials.new('Slate')
    base.use_nodes = True
    base.node_tree.nodes.get('Principled BSDF').inputs['Base Color'].default_value = (.105,.12,.125,1)
    ground.data.materials.append(base)
    s.world = bpy.data.worlds.new('Studio')
    s.world.color = (.24,.24,.24)
    for title,pos,scale,width,power in [('Window',(-1.45,-1.4,2),1.65,.85,95),
                                         ('Bounce',(1.6,-.75,.95),2.2,1.3,28),
                                         ('Edge',(.75,1.3,1.6),1.2,.26,64)]:
        bpy.ops.object.light_add(type='AREA')
        light = bpy.context.object
        light.name = title
        aim(light,pos)
        light.data.shape = 'RECTANGLE'
        light.data.size = H*width
        light.data.size_y = H*scale
        light.data.energy = power*H*H
    for title,pos in [('Front',(0,-4,.49)),('Quarter',(2.7,-3,1.91))]:
        bpy.ops.object.camera_add()
        cam = bpy.context.object
        cam.name = title
        aim(cam,pos)
        cam.data.type = 'ORTHO'
        cam.data.ortho_scale = H*max(1.28,2.8*max(max(r[1:3]) for r in rows))
        cam.data.clip_start = H*.01
        cam.data.clip_end = H*100
    s.camera = cam
    s.render.engine = 'CYCLES'
    s.cycles.samples = 16
    s.cycles.seed = 12
    s.cycles.use_denoising = True
    s.render.resolution_x,s.render.resolution_y = 400,480
    s.render.resolution_percentage = 100
    s.render.image_settings.file_format = 'PNG'
    s.render.image_settings.color_mode = 'RGB'
    s.view_settings.view_transform = 'AgX'
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.wm.save_as_mainfile(filepath=str(folder/'study.blend'))


def check():
    bpy.ops.wm.open_mainfile(filepath=str(folder/'study.blend'),use_scripts=False,load_ui=False)
    s = bpy.context.scene
    obj = s.objects[name]
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    require(all(e.is_manifold and e.is_contiguous for e in bm.edges),'Open or inconsistent shell')
    volume = bm.calc_volume(signed=True)
    require(volume>0 and min(f.calc_area() for f in bm.faces)>0,'Degenerate shell')
    from mathutils.bvhtree import BVHTree
    tree = BVHTree.FromBMesh(bm)
    bm.faces.ensure_lookup_table()
    require(not any(i<j and set(bm.faces[i].verts).isdisjoint(bm.faces[j].verts)
                    for i,j in tree.overlap(tree)), 'Non-adjacent faces overlap')
    min_z = min(v.co.z for v in bm.verts)
    require(abs(min_z)<1e-7 and abs(obj.dimensions.z/H-1)<.003,'Height or contact changed')
    result = dict(blender=bpy.app.version_string,vertices=len(bm.verts),volume_m3=volume,
                  height_m=obj.dimensions.z,min_z_m=min_z,radial_wall_m=wall*H,
                  views=['Front','Quarter'],samples=s.cycles.samples,seed=s.cycles.seed)
    bm.free()
    for title in result['views']:
        s.camera = s.objects[title]
        s.render.filepath = str(folder/(title+'.png'))
        bpy.ops.render.render(write_still=True)
    write(folder/'check.json',result)


if task=='build':
    build()
elif task=='check':
    check()
else:
    raise ValueError('Unknown task')
