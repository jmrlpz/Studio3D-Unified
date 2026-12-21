"""Author the tiny all-original metrology fixture; no downloaded assets or render jobs."""
import math
from pathlib import Path
import sys
import bpy
from mathutils import Matrix, Vector

out = Path(sys.argv[sys.argv.index('--')+1]).resolve()
if out.exists():
    raise ValueError('Choose a new fixture filename')
out.parent.mkdir(parents=True,exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)

def mesh_obj(name, verts, faces):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj

# Inclined shelves, a scarp, an open gap, and a slope steeper than the fixture threshold.
# Write world-defined patches into a nonuniformly transformed, rotated terrain mesh.
patches = [(-7,-3.4,.2,.11,-.09), (-3.4,-2.15,.58,.11,-.09), (-2.15,.5,.36,-.08,-.06),
           (1.12,2.2,.1,1.1,.04), (2.2,7,1.2,-.08,.04)]
terrain_world = (Matrix.Translation((.32,-.54,.18)) @ Matrix.Rotation(.22,4,'Z')
                 @ Matrix.Rotation(.17,4,'Y') @ Matrix.Diagonal(Vector((.8,1.21,.94,1.))))
heldout = '--heldout' in sys.argv
if heldout:
    terrain_world = (Matrix.Translation((-.63,.87,-.45)) @ Matrix.Rotation(-.52,4,'Z')
                     @ Matrix.Rotation(-.28,4,'Y') @ Matrix.Diagonal(Vector((-1.2,.75,1.3,1.))))
inv = terrain_world.inverted()
points, faces = [], []
for left,right,base,dx,dy in patches:
    start = len(points)
    for x,y in ((left,-4),(right,-4),(right,4),(left,4)):
        p = Vector((x,y,base+dx*(x-left)+dy*y))
        points.append(tuple(inv @ p))
    faces.append(tuple(range(start,start+4)))
if heldout:
    # A new discretized convex/concave hillside, missing triangles over a central
    # ribbon, plus an overlapping upper shelf. Mirror and nonuniform object scale.
    points, faces = [], []
    for i in range(28):
        x = -7+i*.5
        for j in range(16):
            y = -4+j*.5
            if .25 < x < 1.5 and -2.5 < y < 2.5:
                continue
            start = len(points)
            for xx,yy in ((x,y),(x+.5,y),(x+.5,y+.5),(x,y+.5)):
                z = .21*math.sin(1.3*xx) + .055*yy*yy + .14*math.cos(1.8*yy+.4*xx)
                points.append(tuple(inv @ Vector((xx,yy,z))))
            faces.extend([(start+2,start+1,start),(start+3,start+2,start)])
    start=len(points)
    for x,y in ((-4,1),(-2,1),(-2,3),(-4,3)):
        points.append(tuple(inv @ Vector((x,y,.8+.1*(x+3)))))
    faces.append((start+3,start+2,start+1,start))
terrain = mesh_obj('BenchGround',points,faces)
terrain.matrix_world = terrain_world

# Asymmetric narrow metrology peg; four witnesses around a real basal face.
# Deliberately not centered on local origin: base centroid (.37,-.23,-.15).
base = [(.19,-.37,-.15),(.55,-.37,-.15),(.55,-.09,-.15),(.19,-.09,-.15)]
top = [(x+.035,y+.018,.36) for x,y,_ in base]
proto = mesh_obj('OffsetFoot',base+top,[(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)])
proto.location = (12,0,1)
terrain.color = (.21,.28,.17,1)
proto.color = (.72,.32,.11,1)
bpy.ops.wm.save_as_mainfile(filepath=str(out),compress=True)
