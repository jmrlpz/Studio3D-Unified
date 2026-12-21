"""New, first-party geometry controls and actual CPU native captures."""
import json
import math
from pathlib import Path
import sys
import time

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector
from mathutils.geometry import intersect_line_line

MARKS=([255,0,0],[0,255,0],[0,0,255])
W,H=512,384
CAMERAS=("Fit left","Fit right","Witness")
TARGET="Editable form"


def write(file,value):
    file.write_text(json.dumps(value,indent=2)+"\n",encoding="utf8")


def material(name,rgb,rough=.55,emission=False):
    m=bpy.data.materials.new(name);m.use_nodes=True
    if emission:
        nt=m.node_tree;nt.nodes.clear()
        out=nt.nodes.new("ShaderNodeOutputMaterial");e=nt.nodes.new("ShaderNodeEmission")
        e.inputs["Color"].default_value=(*rgb,1)
        nt.links.new(e.outputs[0],out.inputs["Surface"])
    else:
        p=m.node_tree.nodes.get("Principled BSDF")
        p.inputs["Base Color"].default_value=(*rgb,1);p.inputs["Roughness"].default_value=rough
    return m


def render(scene,filename):
    scene.render.filepath=str(filename)
    bpy.ops.render.render(write_still=True)


def build(out,kind):
    out.mkdir(parents=True,exist_ok=False)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s=bpy.context.scene
    s.unit_settings.system="METRIC"
    s.render.engine="CYCLES";s.cycles.device="CPU";s.cycles.samples=8;s.cycles.seed=67
    s.render.threads_mode="FIXED";s.render.threads=2
    s.render.resolution_x=W;s.render.resolution_y=H;s.render.resolution_percentage=100
    s.render.image_settings.file_format="PNG";s.render.image_settings.color_mode="RGB"
    s.render.image_settings.color_depth="8";s.render.film_transparent=False
    s.world=bpy.data.worlds.new("Room");s.world.use_nodes=True
    bg=s.world.node_tree.nodes.get("Background")
    bg.inputs[0].default_value=(.16,.17,.20,1)
    leaf=kind=="blade"
    nx,ny=(17,25) if leaf else (21,15)
    coords=[];dest=[];quads=[];indices=[]
    for j in range(ny):
        t=j/(ny-1); v=2*t-1
        edge=(.033+.185*math.sin(math.pi*t)**.84) if leaf else (.23-.072*t+.018*math.sin(5*t))
        loc=(.033*math.sin(4*t)-.012*t) if leaf else (.02*v*v-.016*v)
        for i in range(nx):
            u=2*i/(nx-1)-1
            x=loc+edge*u*(1+.065*math.sin(16*t+u))
            y=(.36 if leaf else .24)*v
            z=.082*u*u+.012*math.sin(21*t+5*u)*abs(u)+(.032 if leaf else -.09)*v*v
            z+=.014*math.cos(8*t)*(1-abs(u))+.025
            coords.append((x,y,z))
            protected=j in (0,ny-1) or i in (0,nx-1) or (leaf and j<3)
            soft=(1-abs(u)**3)*math.sin(math.pi*t)**2
            lift=soft*(.026*math.exp(-(((u+.40)/.50)**2+((t-.56)/.22)**2))
                      -.023*math.exp(-(((u-.38)/.46)**2+((t-.65)/.21)**2)))
            if not leaf:
                lift=soft*(.036*math.exp(-(((u+.24)/.73)**2+((t-.51)/.30)**2))
                           -.026*math.exp(-(((u-.68)/.52)**2+((t-.65)/.28)**2)))
            dest.append((x+.13*lift,y,z+lift) if not protected else (x,y,z))
            if not protected: indices.append(j*nx+i)
            if j<ny-1 and i<nx-1:
                a=j*nx+i;quads.append((a,a+1,a+nx+1,a+nx))
    anchor_ij=((int(nx*.29),int(ny*.55)),(int(nx*.70),int(ny*.66)),(int(nx*.52),int(ny*.45)))
    ids=[j*nx+i for i,j in anchor_ij]
    m=bpy.data.meshes.new("Corrugated single-user cage")
    m.from_pydata(coords,[],quads);m.update()
    mesh=bpy.data.objects.new(TARGET,m);s.collection.objects.link(mesh)
    grp=mesh.vertex_groups.new(name="Allowed local correction");grp.add(indices,1.,"REPLACE")
    for f in m.polygons:f.use_smooth=True
    m.materials.append(material("Matte technical sample",(.08,.31,.068) if leaf else (.19,.24,.30)))
    floor=bpy.data.meshes.new("Studio floor")
    floor.from_pydata([(-4,-4,-.31),(4,-4,-.31),(4,4,-.31),(-4,4,-.31)],[],[(0,1,2,3)])
    plane=bpy.data.objects.new("Studio floor",floor);s.collection.objects.link(plane)
    floor.materials.append(material("Backdrop",(.13,.10,.078)))
    for name,position in zip(CAMERAS,((.58,-1.13,.93),(-.98,-.39,.72),(.36,.97,.81))):
        d=bpy.data.cameras.new(name);cam=bpy.data.objects.new(name,d);s.collection.objects.link(cam)
        cam.location=position;cam.rotation_euler=(Vector((0,0,.04))-cam.location).to_track_quat("-Z","Y").to_euler()
        d.type="ORTHO";d.ortho_scale=1.02
    s.camera=s.objects[CAMERAS[0]]
    d=bpy.data.lights.new("Fixed rake","AREA");d.energy=50;d.shape="DISK";d.size=.60
    l=bpy.data.objects.new("Fixed rake",d);s.collection.objects.link(l);l.location=(-.64,-.47,.62)
    l.rotation_euler=(Vector((0,0,.025))-l.location).to_track_quat("-Z","Y").to_euler()
    bpy.context.view_layer.update()
    bpy.ops.wm.save_as_mainfile(filepath=str(out/"source.blend"),compress=True,copy=True)
    for v,p in zip(m.vertices,dest):v.co=p
    bpy.context.view_layer.update()
    bpy.ops.wm.save_as_mainfile(filepath=str(out/"teacher.blend"),compress=True,copy=True)
    write(out/"teacher-cage.json",dict(coords=dest,anchors=ids,outside=sorted(set(range(len(coords)))-set(indices))))
    def projected(cam):
        points=[world_to_camera_view(s,cam,Vector(dest[i])) for i in ids]
        return [[round(p.x*W-.5)+.5,round((1-p.y)*H-.5)+.5] for p in points]
    manual=dict(schema="studio3d.local-landmarks.v1",source="source.blend",object=mesh.name,group=grp.name,
                width=W,height=H,max_move_m=.050,radius_m=.29,tolerance_px=1.65,anchors=ids,
                fit={n:projected(s.objects[n]) for n in CAMERAS[:2]},holdout={CAMERAS[-1]:projected(s.objects[CAMERAS[-1]])})
    write(out/"manual.json",manual)
    cfg=dict(schema="studio3d.coded-plates.v1",template="manual.json",rgb_ids=MARKS,component_area_px=[24,350],
             plates={n:f"coded-{i}.png" for i,n in enumerate(CAMERAS[:2])})
    write(out/"plates.json",cfg)
    write(out/"duplicate.json",cfg|{"plates":cfg["plates"]|{CAMERAS[0]:"duplicate-coded.png"}})
    mesh.hide_render=plane.hide_render=l.hide_render=True
    bg.inputs[0].default_value=(0,0,0,1)
    s.view_settings.view_transform="Standard"
    tag_objects=[]
    for i,rgb in zip(ids,MARKS):
        data=bpy.data.meshes.new("Tag")
        data.from_pydata([(-.010,-.010,0),(.010,-.010,0),(.010,.010,0),(-.010,.010,0)],[],[(0,1,2,3)])
        tag=bpy.data.objects.new("Tag",data);s.collection.objects.link(tag);tag.location=dest[i]
        data.materials.append(material("RGB tag",[c/255 for c in rgb],emission=True))
        tag_objects.append(tag)
    for i,n in enumerate(CAMERAS[:2]):
        s.camera=s.objects[n]
        for tag in tag_objects:tag.rotation_euler=s.camera.rotation_euler
        render(s,out/f"coded-{i}.png")
    if leaf:
        s.camera=s.objects[CAMERAS[0]]
        for tag in tag_objects:tag.rotation_euler=s.camera.rotation_euler
        dup=tag_objects[0].copy();s.collection.objects.link(dup)
        dup.location+=s.camera.matrix_world.to_quaternion()@Vector((.09,.05,0))
        render(s,out/"duplicate-coded.png")


def native(out,source,request):
    bpy.ops.wm.open_mainfile(filepath=str(source),use_scripts=False,load_ui=False)
    s=bpy.context.scene; ob=s.objects[TARGET];mesh=ob.data
    request=json.loads(request.read_text())
    def ray(n,q):
        camera=s.objects[n];dep=bpy.context.evaluated_depsgraph_get()
        P=camera.calc_matrix_camera(dep,x=W,y=H,scale_x=1,scale_y=1)
        inverse=(P@camera.matrix_world.inverted()).inverted()
        x=2*q[0]/W-1;y=1-2*q[1]/H
        v=[inverse @ Vector((x,y,z,1)) for z in (-1,.5)]
        return [p.to_3d()/p.w for p in v]
    ids=request["anchors"];coords=[v.co.copy() for v in mesh.vertices]
    proposed=[]
    for j,i in enumerate(ids):
        segments=[ray(n,q[j]) for n,q in request["fit"].items()]
        x,y=intersect_line_line(*segments[0],*segments[1])
        proposed.append(((x+y)*.5)-coords[i])
    # Credible direct bpy baseline: exact authored hits and simpler Euclidean taper.
    group=ob.vertex_groups[request["group"]]
    ob.shape_key_add(name="Basis",from_mix=False)
    key=ob.shape_key_add(name="Direct bpy edit",from_mix=False)
    for i,c in enumerate(coords):
        if i in ids:
            key.data[i].co=c+proposed[ids.index(i)]
        elif any(g.group==group.index and g.weight>0 for g in mesh.vertices[i].groups):
            weights=[max(0,1-(c-coords[j]).length/request["radius_m"])**3 for j in ids]
            w=max(sum(weights),1.)
            key.data[i].co=c+sum((d*x/w for d,x in zip(proposed,weights)),Vector())
    key.value=1
    bpy.ops.wm.save_as_mainfile(filepath=str(out),compress=True,copy=True)


def inspect(scene_path,ground,out):
    bpy.ops.wm.open_mainfile(filepath=str(scene_path),load_ui=False,use_scripts=False)
    s=bpy.context.scene; obj=s.objects[TARGET];m=obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    truth=json.loads(ground.read_text());reference=truth["coords"];ids=truth["anchors"]
    coords=[m.matrix_world@v.co for v in m.data.vertices]
    def rms(ls):return (sum(ls)/len(ls))**.5
    errors=[(v-Vector(t)).length_squared for v,t in zip(coords,reference)]
    witnesses={}
    for n in CAMERAS:
        def q(v):return world_to_camera_view(s,s.objects[n],v)
        witnesses[n]=[((q(coords[i]).x-q(Vector(reference[i])).x)**2*W**2+
                      (q(coords[i]).y-q(Vector(reference[i])).y)**2*H**2)**.5 for i in ids]
    write(out/"inspection.json",dict(vertex_count=len(coords),faces=len(obj.data.polygons),
          full_cage_rmse_mm=1000*rms(errors),anchor_rmse_mm=1000*rms([errors[i] for i in ids]),
          protected_max_displacement_mm=1000*max(errors[i]**.5 for i in truth["outside"]),
          px=witnesses,shape_keys=list(obj.data.shape_keys.key_blocks.keys()) if obj.data.shape_keys else []))


if __name__=="__main__":
    cmd,*args=sys.argv[sys.argv.index("--")+1:]
    if cmd=="build":
        build(Path(args[0]).resolve(),args[1])
    elif cmd=="native":
        native(*(Path(a).resolve() for a in args))
    elif cmd=="capture":
        scene,ground,out=map(lambda a:Path(a).resolve(),args)
        out.mkdir(parents=True,exist_ok=False)
        inspect(scene,ground,out)
        sc=bpy.context.scene
        wall=[]
        for mark,n in zip(("matched","alternate"),(CAMERAS[0],CAMERAS[-1])):
            sc.camera=sc.objects[n];t=time.perf_counter()
            render(sc,out/f"{mark}.png");wall.append(time.perf_counter()-t)
        write(out/"render-seconds.json",wall)
