"""Physical finishing on both branches. Preserve the selected film sockets."""
from pathlib import Path
import sys,math,bpy
from mathutils import Vector
import random

seed=random.Random(91)
args=sys.argv[sys.argv.index('--')+1:]
source,dest=map(lambda p:Path(p).resolve(),args[:2])
dest.mkdir()
bpy.ops.wm.open_mainfile(filepath=str(source),use_scripts=False,load_ui=False)
s=bpy.context.scene
# Scattered pores at the coffee/air interface, with two interrupted rafts.
crema=bpy.data.materials.new('Crema | edge')
if not crema.node_tree:crema.use_nodes=True
p=crema.node_tree.nodes.get('Principled BSDF')
p.inputs['Base Color'].default_value=(.24,.097,.029,1)
p.inputs['Roughness'].default_value=.29
for i in range(108):
    a=seed.gauss(.85,.42) if i<70 else seed.gauss(3.8,.29)
    r=.038-abs(seed.gauss(0,.00085))
    size=seed.uniform(.0001,.00053)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=10,ring_count=6,radius=size,
         location=(r*math.cos(a),r*math.sin(a),.069))
    bubble=bpy.context.object
    bubble.name='Foam'
    bubble.parent=s.objects['Morning coffee']
    bubble.scale.z=.38
    bubble.data.materials.append(crema)

# Roll at the unsupported leading edge, zero at the compass and cup footprints.
chart=s.objects['Contour print']
bpy.ops.object.select_all(action='DESELECT')
chart.select_set(True)
bpy.context.view_layer.objects.active=chart
bpy.ops.object.mode_set(mode='EDIT')
bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.mesh.subdivide(number_cuts=96)
bpy.ops.object.mode_set(mode='OBJECT')
for v in chart.data.vertices:
    x,y,z=v.co
    k=max(0.,(-y-.106)/.03275)**2
    v.co.z+=k*(.0016+.0014*math.sin(36*x+2))*(1-min(1.,max(0.,(x-.05)/.025)))
ink=chart.data.materials[0]
t=ink.node_tree
pb=t.nodes.get('Principled BSDF')
def texture_bump(t,p,scale,depth,amount):
    tex=t.nodes.new('ShaderNodeTexCoord')
    tex.location=(-1110,-480)
    noise=t.nodes.new('ShaderNodeTexNoise')
    noise.location=(-865,-480)
    noise.inputs['Scale'].default_value=scale
    noise.inputs['Detail'].default_value=3
    bump=t.nodes.new('ShaderNodeBump')
    bump.location=(-330,-460)
    bump.inputs['Distance'].default_value=depth
    bump.inputs['Strength'].default_value=amount
    t.links.new(tex.outputs['Object'],noise.inputs['Vector'])
    t.links.new(noise.outputs['Fac'],bump.inputs['Height'])
    t.links.new(bump.outputs[0],p.inputs['Normal'])
texture_bump(t,pb,2450,.00014,.55)
# Rolling marks only on the turned bezel, preserve shared stud.
o=s.objects['Bezel']
mat=o.material_slots[0].material.copy()
o.material_slots[0].link='OBJECT'
o.material_slots[0].material=mat
texture_bump(mat.node_tree,mat.node_tree.nodes.get('Principled BSDF'),780,.000025,.36)
# The unconnected stock wax stud is a second witness. Do not edit its graph.
s.objects['Window'].data.size=.138
s.objects['Window'].data.size_y=.158
s.objects['Cool return'].data.energy=.98
s.objects['Warm sliver'].data.energy=.36
s.objects['Skylight'].data.energy=.73
s.view_settings.exposure=-.14
s.frame_set(34)
bpy.ops.wm.save_as_mainfile(filepath=str(dest/'crafted.blend'))
