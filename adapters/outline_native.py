"""Build only in a new scene. The original and trial remain separate."""
import json
import math
from pathlib import Path
import statistics
import sys

import bpy
import bmesh
from mathutils import Vector

out = Path(sys.argv[-2])
data = json.loads((out/'shape.json').read_text())
height = data['height']


def check():
    obj = bpy.data.objects['Envelope']
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    try:
        if (any(not e.is_contiguous for e in bm.edges) or
                any(f.calc_area() <= 1e-14 for f in bm.faces) or
                abs(obj.dimensions.z-height)>height*1e-5 or bm.calc_volume(signed=True)<=0):
            raise ValueError('Rejected topology, winding or height')
        return dict(faces=len(bm.faces), height=obj.dimensions.z,
                    exposure=bpy.context.scene.view_settings.exposure)
    finally:
        bm.free()


def capture(name):
    scene.render.filepath = str(out/(name+'.png'))
    bpy.ops.render.render(write_still=True)
    img = bpy.data.images.load(scene.render.filepath,check_existing=False)
    img.colorspace_settings.name = 'Non-Color'
    pixels = img.pixels[:]
    values = [pixels[i:i+3] for i in range(0,len(pixels),4) if pixels[i+3]>.99]
    return dict(median=statistics.median(sum(v)/3 for v in values),
                clip=sum(max(v)>=.99 for v in values)/len(values))


def envelope(scene,data):
    rings = data['rings']
    n = len(rings[0])
    vertices = [v for ring in rings for v in ring]
    faces = []
    for i in range(len(vertices)-n):
        j = i+1 if (i+1)%n else i+1-n
        faces.append((i,j,j+n,i+n))
    faces.extend([list(reversed(range(n))),list(range(len(vertices)-n,len(vertices)))])
    mesh = bpy.data.meshes.new('Measured sections')
    mesh.from_pydata(vertices,[],faces)
    for poly in mesh.polygons:
        poly.use_smooth = len(poly.vertices)==4
    mesh.update()
    obj = bpy.data.objects.new('Envelope',mesh)
    scene.collection.objects.link(obj)
    mat = bpy.data.materials.new('Display estimate')
    mat.use_nodes = True
    color = [((x+.055)/1.055)**2.4 if x>.04045 else x/12.92 for x in data['color']]
    mat.node_tree.nodes.get('Principled BSDF').inputs['Base Color'].default_value = (*color,1)
    mesh.materials.append(mat)
    return obj


def build():
    global scene
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    obj = envelope(scene,data)
    vertices = [v for ring in data['rings'] for v in ring]
    bpy.ops.object.camera_add(location=(0,-4*height,height/2),rotation=(math.pi/2,0,0))
    scene.camera = bpy.context.object
    cam = scene.camera.data
    cam.type = 'ORTHO'
    cam.ortho_scale = max(height,2*max(abs(v[0]) for v in vertices))*1.22
    cam.clip_start = height*.01
    for x,power in [(-2,230),(2,70)]:
        bpy.ops.object.light_add(type='AREA',location=(x*height,-2*height,2*height))
        light = bpy.context.object
        light.rotation_euler = (Vector((0,0,height/2))-light.location).to_track_quat('-Z','Y').to_euler()
        light.data.energy = power*height**2
        light.data.size = height*2
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = 6
    scene.cycles.seed = 31
    scene.render.resolution_x = scene.render.resolution_y = 256
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = True
    scene.view_settings.view_transform = 'Standard'
    check()
    bpy.ops.wm.save_as_mainfile(filepath=str(out/'baseline.blend'))
    before = capture('baseline')
    target = statistics.mean(data['color'])
    # Estimate stops using inverse sRGB. Judge the actual PNG in display space.
    ev = max(-2,min(2,2.4*math.log2((target+.055)/(before['median']+.055))))
    if max(data['color'])>=.99:
        ev = -1.0  # diagnostic bracket only, not evidence for finish
    scene.view_settings.exposure = ev
    after = capture('trial')
    keep = (abs(after['median']-target)+.003 < abs(before['median']-target)
            and after['clip']<=before['clip'] and .01<target<.95
            and max(data['color'])<.99)
    if not keep:
        bpy.ops.wm.open_mainfile(filepath=str(out/'baseline.blend'),use_scripts=False)
    check()
    bpy.context.scene.render.filepath = '//preview.png'
    bpy.ops.wm.save_as_mainfile(filepath=str(out/'candidate.blend'))
    (out/'decision.json').write_text(json.dumps(dict(before=before,after=after,target=target,
        trial_ev=ev,kept=keep),indent=2))


if sys.argv[-1]=='stage':
    from runpy import run_path
    run_path(str(Path(__file__).with_name('product_stage.py')),init_globals=dict(envelope=envelope,data=data,out=out,check=check))
elif sys.argv[-1]=='build':
    build()
else:
    bpy.ops.wm.open_mainfile(filepath=str(out/'candidate.blend'),use_scripts=False)
    decision = json.loads((out/'decision.json').read_text())
    actual = check()
    expected = decision['trial_ev'] if decision['kept'] else 0
    if abs(actual['exposure']-expected)>1e-5:
        raise ValueError('Exposure readback mismatch')
    (out/'verified.json').write_text(json.dumps(actual | decision,indent=2))
