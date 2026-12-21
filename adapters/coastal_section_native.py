"""Editable coastal bedrock, joint-pocket vegetation and tidal nearshore.
Blender: blender -b --factory-startup --disable-autoexec -t 1 --python adapters/coastal_section_native.py -- --out NEW
Library use: import and call build(section, mode="fracture", quality="master").
"""
from pathlib import Path
import argparse,json,math,random,sys,time,hashlib
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from studio3d.coastal_section import CoastalSection,SEATS,sat,smooth
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

def _mesh(name,vs,fs,col):
    m=bpy.data.meshes.new(name);m.from_pydata(vs,[],fs);m.update()
    o=bpy.data.objects.new(name,m);col.objects.link(o);return o
def _mat(name,color,rough):
    m=bpy.data.materials.new(name);m.diffuse_color=(*color,1);m.use_nodes=True
    n=m.node_tree.nodes.get("Principled BSDF");n.inputs["Base Color"].default_value=(*color,1)
    n.inputs["Roughness"].default_value=rough
    return m
def _node_mat():
    m=_mat("coastal.native.bedded_siltstone",(.20,.16,.113),.78);t=m.node_tree;n=t.nodes;l=t.links
    bs=n.get("Principled BSDF")
    # Object space is in metres. Distinct geological fields originate in actual mesh construction.
    tc=n.new("ShaderNodeTexCoord")
    mapping=n.new("ShaderNodeVectorMath");mapping.operation="MULTIPLY";mapping.inputs[1].default_value=(2.8,2.7,7.0)
    l.new(tc.outputs["Object"],mapping.inputs[0])
    ns=n.new("ShaderNodeTexNoise");ns.inputs["Scale"].default_value=1.;ns.inputs["Detail"].default_value=4.;ns.inputs["Roughness"].default_value=.64
    l.new(mapping.outputs[0],ns.inputs["Vector"])
    ramp=n.new("ShaderNodeValToRGB");r=ramp.color_ramp
    r.elements[0].position=.22;r.elements[0].color=(.100,.081,.063,1)
    r.elements[1].position=.78;r.elements[1].color=(.41,.335,.239,1);l.new(ns.outputs["Fac"],ramp.inputs[0])
    wet=n.new("ShaderNodeAttribute");wet.attribute_name="s3d_wetness"
    mx=n.new("ShaderNodeMixRGB");mx.blend_type="MULTIPLY";mx.inputs[2].default_value=(.38,.46,.49,1)
    l.new(wet.outputs["Fac"],mx.inputs[0]);l.new(ramp.outputs["Color"],mx.inputs[1]);l.new(mx.outputs[0],bs.inputs["Base Color"])
    rg=n.new("ShaderNodeMapRange");rg.inputs["To Min"].default_value=.79;rg.inputs["To Max"].default_value=.33
    l.new(wet.outputs["Fac"],rg.inputs["Value"]);l.new(rg.outputs[0],bs.inputs["Roughness"])
    bump=n.new("ShaderNodeBump");bump.inputs["Strength"].default_value=.25;bump.inputs["Distance"].default_value=.036
    grain=n.new("ShaderNodeTexNoise");grain.inputs["Scale"].default_value=82.;grain.inputs["Detail"].default_value=2.4
    l.new(tc.outputs["Object"],grain.inputs["Vector"]);l.new(grain.outputs["Fac"],bump.inputs["Height"]);l.new(bump.outputs["Normal"],bs.inputs["Normal"])
    return m

def observed_surface(obj):
    # Geometry is authored in local metric coordinates, object transform is identity.
    tree=BVHTree.FromPolygons([v.co[:] for v in obj.data.vertices],[p.vertices[:] for p in obj.data.polygons],all_triangles=True)
    def sample(x,y):
        hit,nrm,idx,dist=tree.ray_cast((x,y,24),(0,0,-1),60.)
        if hit is None:return None
        return float(hit.z),tuple(nrm)
    return sample,tree

def _plant_patch(g,surface,col,quality):
    rng=random.Random(g.seed+117); vs=[];fs=[];slots=[];placements=[];witness=[]
    mats=[_mat("coastal.botany.fescue",(.114,.139,.047),.71),_mat("coastal.botany.salt_bent",(.237,.24,.095),.74),_mat("coastal.botany.thrift",(.218,.318,.109),.66),_mat("coastal.botany.florets",(.532,.275,.296),.73)]
    nplants=150
    # Clusters share exposure/shelter; no plants in structural footings or low saltwater.
    for _ in range(15000):
        if len(placements)>=nplants: break
        x=rng.uniform(-g.length*.47,g.length*.47);y=rng.uniform(-4.0,4.3)
        edge=y-g.front(x)
        if (g.corridor and g.corridor.distance(x,y)<.42) or not -.22<edge<6 or any(q.distance(x,y)<.35 for q in g.seats):continue
        p=.09+.75*(.5+.5*math.sin(.59*x+.27*y+g.phi))**2*(.5+.5*math.cos(.94*y-.17*x))**2+.17*math.exp(-((edge-.5)/.65)**2)
        if rng.random()>p:continue
        hit=surface(x,y)
        if hit is None or hit[0]<g.tide+.95 or hit[1][2]<.76:continue
        h,nrm=hit;scale=rng.uniform(.65,1.25); species=rng.random()>.72
        placement=(x,y,h); placements.append(placement)
        # Five micro-footprint samples; basal vertices individually seated against actual triangles.
        angles=[2*math.pi*k/5 for k in range(5)]
        bases=[(x+.020*scale*math.cos(a),y+.020*scale*math.sin(a)) for a in angles]
        roots=[surface(u,v) for u,v in bases]
        if any(q is None for q in roots):raise ValueError("Unsupported basal footprint")
        for j in range(8 if quality=='master' else 5):
            phi=rng.uniform(0,math.tau);u,v=bases[j%5];zz=roots[j%5][0]-.003
            dx,dy=math.cos(phi),math.sin(phi)
            witness.append(len(vs)+1)
            length=rng.uniform(.09,.26)*scale*(.65 if species else 1)
            w=rng.uniform(.006,.013)*scale if not species else rng.uniform(.009,.023)
            rise=length*rng.uniform(.51,1.04);out=length*rng.uniform(.25,.84);base=len(vs)
            # Ribbon with cupped midrib and pointed, wind-tipped blade.
            for t in (0.,.5,.84):
                width=w*(1-t*.53);c=(u+out*t*t*dx,v+out*t*t*dy,zz+rise*(1.37*t-.46*t*t))
                vs.extend([(c[0]-dy*width,c[1]+dx*width,c[2]),(c[0],c[1],c[2]+width*.38*t),(c[0]+dy*width,c[1]-dx*width,c[2])])
            vs.append((u+out*dx+.024*scale,v+out*dy,zz+rise*.89))
            mat=(2 if species else j%2)
            for k in (0,3):
                for a in (0,1):
                    fs.append(tuple(base+b for b in (k+a,k+a+1,k+a+4,k+a+3)));slots.append(mat)
            for k in (6,7):fs.append((base+k,base+k+1,base+9));slots.append(mat)
        if species:
            top=(x+.013*scale,y+.007*scale,h+rng.uniform(.16,.29)*scale);i=len(vs);w=.003
            vs.extend([(x-w,y,h-.003),(x+w,y,h-.003),(top[0]+w,top[1],top[2]),(top[0]-w,top[1],top[2])]);fs.append((i,i+1,i+2,i+3));slots.append(2)
            for j in range(8):
                a=j*2.4;r=.028*math.sqrt(j/8)*scale;c=(top[0]+r*math.cos(a),top[1]+r*math.sin(a),top[2]+.012*(1-j/8));i=len(vs);fw=.009*scale;vs.append(c)
                for k in range(5):
                    b=k*math.tau/5;vs.append((c[0]+fw*math.cos(b),c[1]+fw*math.sin(b),c[2]+.005))
                for k in range(5):fs.append((i,i+1+k,i+1+(k+1)%5));slots.append(3)
    ob=_mesh("ENV.SaltFescue_and_SeaThrift",vs,fs,col);ob["s3d_role"]="vegetation";ob["s3d_basal_witnesses"]=witness
    for m in mats:ob.data.materials.append(m)
    for poly,idx in zip(ob.data.polygons,slots):poly.material_index=idx
    # The basal midrib vertex of every ribbon was recorded in local float geometry, check nearest surface anew.
    return placements,ob

def _water(g,col,quality):
    vs=[];fs=[];nx,ny=(90,45) if quality=='master' else (42,25)
    for j in range(ny+1):
        y=-16+17*j/ny
        for i in range(nx+1):
            x=-15+30*i/nx;z=g.tide+.029*math.sin(.85*x+1.85*y)+.018*math.sin(-1.12*x+2.28*y+.49)+.008*math.sin(3*x+1.88*y)
            vs.append((x,y,z))
            k=len(vs)-1
            if i and j:fs.append((k-nx-2,k-nx-1,k,k-1))
    ob=_mesh("ENV.Nearshore_Sea",vs,fs,col);ob["s3d_role"]="water"
    m=_mat("coastal.water",(.035,.121,.117),.16);bs=m.node_tree.nodes.get("Principled BSDF")
    bs.inputs["IOR"].default_value=1.333;bs.inputs["Transmission Weight"].default_value=.28
    ns=m.node_tree.nodes.new("ShaderNodeTexNoise");ns.inputs["Scale"].default_value=23;ns.inputs["Detail"].default_value=2.8
    bump=m.node_tree.nodes.new("ShaderNodeBump");bump.inputs["Distance"].default_value=.015;bump.inputs["Strength"].default_value=.13
    tc=m.node_tree.nodes.new("ShaderNodeTexCoord");m.node_tree.links.new(tc.outputs["Object"],ns.inputs['Vector']);m.node_tree.links.new(ns.outputs["Fac"],bump.inputs["Height"]);m.node_tree.links.new(bump.outputs["Normal"],bs.inputs["Normal"])
    ob.data.materials.append(m)
    for p in ob.data.polygons:p.use_smooth=True
    return ob

def build(g=None,mode="weathered",quality="master",include_water=True,include_plants=True,bedrock_material=None,include_scrub=True,mesh_budget=None):
    """Append without changing existing objects/cameras. Stable named native collection and real-mesh support."""
    if g is None:g=CoastalSection()
    if quality not in ('master','runtime'):raise ValueError("quality must be master or runtime")
    col=bpy.data.collections.new("S3D.Environment.Coastal");bpy.context.scene.collection.children.link(col)
    t=time.perf_counter(); res=(194,64,34) if quality=='master' and mode=="weathered" else (154,52,32) if quality=='master' else (88,32,24)
    if mesh_budget is not None:res=tuple(mesh_budget)
    vs,fs,attrs,tags=g.mesh(mode,*res);obj=_mesh("ENV.FracturedCoastalFoundation",vs,fs,col)
    obj["s3d_role"]="geology";obj["s3d_seed"]=g.seed;obj["s3d_method"]=mode
    obj["s3d_units"]="m";obj["s3d_bounds_role"]="clipped study; south is sea"
    for j,attr in enumerate(("s3d_weather","s3d_wetness","s3d_stratum")):
        a=obj.data.attributes.new(attr,'FLOAT','POINT');a.data.foreach_set('value',[tup[j] for tup in attrs])
    # Metre UVs: known projection axes per terrain region; seam only at chart boundaries.
    uv=obj.data.uv_layers.new(name="S3D_MetricUV")
    for poly,tag in zip(obj.data.polygons,tags):
        for loop_i in poly.loop_indices:
            x,y,z=obj.data.vertices[obj.data.loops[loop_i].vertex_index].co
            uv.data[loop_i].uv=(x,y) if tag=="land" else ((x,z) if tag=="face" else (y,z))
    obj.data.materials.append(bedrock_material if bedrock_material is not None else _node_mat());surf,tree=observed_surface(obj)
    roots,plants=(_plant_patch(g,surf,col,quality) if include_plants else ([],None))
    if include_scrub and include_plants:
        import importlib.util
        path=Path(__file__).resolve().with_name("coastal_shrub.py")
        spec=importlib.util.spec_from_file_location("studio3d_coastal_shrub_adapter",path);mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
        shrub,groves,root_ids=mod.shrubs(g,surf,col,quality,_mesh,_mat)
    else:shrub=None;groves=[];root_ids=[]
    sea=_water(g,col,quality) if include_water else None
    report=measure(g,obj,surf,tree,plants,roots,mode)
    report.update(quality=quality,mesh_build_and_checks_s=time.perf_counter()-t,wind_pruned_shrubs=len(groves),woody_root_tips=len(root_ids),
                  buried_root_tips=sum(1 for x,y,z in root_ids if surf(x,y) and surf(x,y)[0]>z))
    report["subgrade_gate_passed"]=not(report["nonmanifold_edges"] or report["footing_misses"] or (report["footing_max_abs_error_m"] or 0)>.005 or report["basal_missing"] or report["basal_max_float_m"]>.008 or report["basal_max_penetration_m"]>.008)
    if not report["subgrade_gate_passed"]:
        # Do not pass an unsafe runtime LOD to production. Preserve the caller's existing source objects.
        ids=[o for o in col.objects]
        for ob_bad in ids:bpy.data.objects.remove(ob_bad,do_unlink=True)
        bpy.data.collections.remove(col)
        raise ValueError("Native support/footprint export veto: "+json.dumps(report)+". Increase terrain sampling or enlarge the level footprint and retry in a fresh destination.")
    return dict(collection=col,geology=obj,plants=plants,scrub=shrub,water=sea,surface=surf,section=g,report=report)
def measure(g,obj,surf,tree,plants,roots,mode):
    seats=[]
    for seat in g.seats:
        for ix in range(15):
            for iy in range(9):
                x=seat.xmin+(seat.xmax-seat.xmin)*ix/14;y=seat.ymin+(seat.ymax-seat.ymin)*iy/8
                q=surf(x,y)
                seats.append(None if q is None else q[0]-seat.z)
    neg=[]
    for p in obj.data.polygons:
        if p.center.z<-.18 and p.center.z>g.tide+.1 and abs(p.center.x)<g.length*.48 and p.normal.y<-.17 and p.normal.z<-.16:
            neg.append(p.area)
    topology={}
    for p in obj.data.polygons:
        for a,b in p.edge_keys:topology[(a,b)]=topology.get((a,b),0)+1
    # A ray from above through the front surface can hit roof, recess underside and lower shelf.
    triple=0;n=0;reach=[]
    for ix in range(67):
        x=g.length*(ix/66-.5)*.96
        for iy in range(36):
            y=g.front(x)-1.55+iy*.089;pos=Vector((x,y,4));ds=[]
            for _ in range(8):
                hit,nrm,idx,dist=tree.ray_cast(pos,(0,0,-1),13)
                if hit is None:break
                ds.append((float(hit.z),float(nrm.z)));pos=hit+Vector((0,0,-.0004))
            # exclude the bottom cap and count only spans with a void open ABOVE current high tide.
            if len(ds)>=4:
                for i in range(len(ds)-1):
                    if ds[i][1]<-.08 and ds[i+1][1]>.08 and ds[i][0]>g.tide+.10 and ds[i][0]-ds[i+1][0]>.08:
                        triple+=1;reach.append(ds[i][0]-max(ds[i+1][0],g.tide));break
            n+=1
    # Native vertex witnesses: every bladeÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â€šÂ¬Ã…Â¡Ãƒâ€šÃ‚Â¬ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â€šÂ¬Ã…Â¾Ãƒâ€šÃ‚Â¢s basal center vertex is closest to its actual terrain contact.
    rooterr=[]
    if plants:
        # records below are actual original object-mesh vertices after float32 conversion.
        for k in plants.get("s3d_basal_witnesses",[]): 
            pt=plants.data.vertices[k].co;hit=surf(pt.x,pt.y);rooterr.append(None if hit is None else pt.z-hit[0])
    from collections import Counter
    return dict(seed=g.seed,method=mode,land_triangles=len(obj.data.polygons),land_vertices=len(obj.data.vertices),
                nonmanifold_edges=sum(v!=2 for v in topology.values()),footing_probes=len(seats),footing_misses=sum(q is None for q in seats),
                footing_max_abs_error_m=max((abs(q) for q in seats if q is not None),default=None),
                plants=len(roots),basal_samples=len(rooterr),basal_missing=sum(q is None for q in rooterr),
                basal_max_float_m=max([0.]+[q for q in rooterr if q is not None]),basal_max_penetration_m=max([0.]+[-q for q in rooterr if q is not None]),
                undercut_sloping_surface_m2=sum(neg),shore_vertical_columns=n,dry_recess_columns=triple,
                max_dry_recess_height_m=max(reach,default=0.),caveat="Measured on built native triangles. Coverage describes this seeded facies, not geological or photographic accuracy.")
