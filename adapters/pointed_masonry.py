"""Studio3D local-only, reviewed Blender author; metres and Z-up. See docs/POINTED-MASONRY.md."""
from pathlib import Path
import sys,json,math,hashlib
import bpy,bmesh
from mathutils import Vector
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from studio3d.pointed_masonry import Opening,masonry

def author(opening=None,lod='master',mode='fitted',seed=91,material=None,collection_name='Sanctuary.Masonry'):
    """Append geometry to the active scene without altering existing objects, world or units."""
    if bpy.data.collections.get(collection_name):raise ValueError('refusing to replace existing collection')
    coll=bpy.data.collections.new(collection_name); bpy.context.scene.collection.children.link(coll)
    blocks=masonry(opening or Opening(),lod,mode,seed)
    coll['asset_id']='studio3d.pointed-masonry.v1';coll['unit']='m';coll['asset_lod']=lod
    idx=0; total_tri=0; bad=[]
    def make_mesh(name,verts,faces):
        me=bpy.data.meshes.new(name); me.from_pydata(verts,[],faces); me.update(calc_edges=True)
        bm=bmesh.new();bm.from_mesh(me);bm.normal_update()
        if bm.calc_volume(signed=True)<0:bmesh.ops.reverse_faces(bm,faces=list(bm.faces))
        if any(not e.is_manifold for e in bm.edges) or any(f.calc_area()<1e-12 for f in bm.faces):bad.append(name)
        bm.to_mesh(me);bm.free();me.update()
        # Explicit metre-space UVs: face-box projection, stable repeat scale across LOD.
        uv=me.uv_layers.new(name='Box projection (m)')
        for p in me.polygons:
            ax=max(range(3),key=lambda i:abs(p.normal[i]))
            for li in p.loop_indices:
                v=me.vertices[me.loops[li].vertex_index].co
                uv.data[li].uv=((v.y if ax==0 else v.x),(v.y if ax==2 else v.z))
        ob=bpy.data.objects.new(name,me);coll.objects.link(ob)
        if material:me.materials.append(material)
        return ob
    if lod=='master':
        for st in blocks:
            ob=make_mesh(st.name,st.vertices,st.faces);ob['role']=st.kind;ob['element_id']=st.name
            total_tri+=sum(len(f)-2 for f in st.faces)
    else:
        # Preserve distinct stone islands but join per class; correct winding PER solid, not global.
        for kind in sorted(set(s.kind for s in blocks)):
            vv=[];ff=[]
            for st in (s for s in blocks if s.kind==kind):
                def triple(a,b,c):
                    return (a[0]*(b[1]*c[2]-b[2]*c[1])+a[1]*(b[2]*c[0]-b[0]*c[2])+a[2]*(b[0]*c[1]-b[1]*c[0]))
                vol=sum(triple(st.vertices[f[0]],st.vertices[f[k]],st.vertices[f[k+1]]) for f in st.faces for k in range(1,len(f)-1))
                j=len(vv);vv.extend(st.vertices);ff.extend([tuple(j+x for x in (f if vol>0 else reversed(f))) for f in st.faces])
            ob=make_mesh('masonry.'+kind,vv,ff);ob['role']=kind
            total_tri+=sum(len(f)-2 for f in ff)
    if bad:raise ValueError('Invalid native solids: '+repr(bad[:9]))
    return coll,{'objects':len(coll.objects),'parts':len(blocks),'triangles':total_tri,'bad_meshes':bad}

def look(obj,p):obj.rotation_euler=(Vector(p)-obj.location).to_track_quat('-Z','Y').to_euler()
def run(out,lod,mode,op,seed,render):
    bpy.ops.wm.read_factory_settings(use_empty=True);s=bpy.context.scene
    s.unit_settings.system='METRIC';s.render.engine='CYCLES';s.cycles.device='CPU'
    s.cycles.samples=8;s.cycles.use_denoising=True;s.cycles.seed=23;s.view_settings.view_transform='AgX'
    s.render.threads_mode='FIXED';s.render.threads=2;s.render.resolution_percentage=100
    s.render.resolution_x,s.render.resolution_y=600,480
    s.world=bpy.data.worlds.new('Neutral overcast');s.world.use_nodes=True
    s.world.node_tree.nodes['Background'].inputs[0].default_value=(.63,.68,.72,1)
    s.world.node_tree.nodes['Background'].inputs[1].default_value=.46
    mat=bpy.data.materials.new('Lime sandstone, neutral clay inspection');mat.use_nodes=True
    bs=mat.node_tree.nodes.get('Principled BSDF');bs.inputs['Base Color'].default_value=(.49,.45,.395,1);bs.inputs['Roughness'].default_value=.78
    coll,data=author(op,lod,mode,seed,mat)
    bpy.context.view_layer.update()
    aabb=[[min(v.co[i] for ob in coll.objects for v in ob.data.vertices) for i in range(3)],
          [max(v.co[i] for ob in coll.objects for v in ob.data.vertices) for i in range(3)]]
    data.update(aabb_m=aabb,collection=coll.name,mode=mode,lod=lod,seed=seed,blender=bpy.app.version_string,
        authored=vars(op),frame='+X east, +Y inland, +Z up, metres; threshold centre at origin')
    # Save clean editable asset and GLB without studio cameras/lights/ground.
    bpy.ops.wm.save_as_mainfile(filepath=str(out/'asset.blend'),compress=True)
    if lod=='runtime':
        bpy.ops.export_scene.gltf(filepath=str(out/'asset.glb'),export_format='GLB',export_yup=True,export_animations=False,export_lights=False,export_cameras=False)
    (out/'asset.json').write_text(json.dumps(data,indent=2))
    if not render:return
    camd=bpy.data.cameras.new('Matched');cam=bpy.data.objects.new('Matched',camd);s.collection.objects.link(cam);s.camera=cam
    l=bpy.data.lights.new('Raking softbox','AREA');l.shape='DISK';l.size=3.2;l.energy=1320
    light=bpy.data.objects.new('Raking softbox',l);s.collection.objects.link(light);light.location=(-4,-5,7);look(light,(0,0,2))
    bpy.ops.mesh.primitive_plane_add(size=200,location=(0,0,-.01))
    floor=bpy.context.object;floor.name='Diagnostic ground';surface=bpy.data.materials.new('Diagnostic clay ground');surface.diffuse_color=(.23,.23,.23,1);floor.data.materials.append(surface)
    t=(0,.1,op.peak(.64)*.50);size=max(2*(op.a+op.margin)*1.17,op.peak(.64)*1.39)
    views={'front':((0,-12,t[2]),t,size),'three-quarter':((6,-10,4.0),t,size),
           'rear':((-4,10,3.5),t,size),'side':((10,-1,2.8),t,size),
           'rake':((-2.4,-4.1,op.peak()+.4),(.5,0,op.peak(.25)-.14),1.85),
           'held':((-5.3,-3.3,1.63),(.35,0,2.05),size*.86)}
    for name in render:
        pos,to,scale=views[name];cam.location=pos;camd.type='ORTHO';camd.ortho_scale=scale;look(cam,to)
        s.render.filepath=str(out/(name+'.png'));bpy.ops.render.render(write_still=True)
if __name__=='__main__':
    args=sys.argv[sys.argv.index('--')+1:];out=Path(args[0]).resolve()
    packet=json.loads((out/'request.json').read_text())
    run(out,packet['lod'],packet['mode'],Opening(**packet['dimensions']),packet['seed'],packet['views'])
