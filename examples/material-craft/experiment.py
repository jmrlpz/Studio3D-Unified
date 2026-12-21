"""Build and render copper study. See README; this file owns only its --out directory."""
import argparse
from pathlib import Path
import json, math, sys, time
from math import cos, sin, pi, exp
import bpy
from mathutils import Vector
from mathutils.noise import noise_vector
sys.path.insert(0, str(Path(__file__).resolve().parent))
from layered_copper import ATTRS, Graph, make_layered_copper

def mesh(name, verts, faces, masks=None, mat=None):
    md=bpy.data.meshes.new(name);md.from_pydata(verts,[],faces);md.update()
    ob=bpy.data.objects.new(name,md);bpy.context.collection.objects.link(ob)
    if masks is not None:
        for j,a in enumerate(ATTRS):
            md.attributes.new(a,"FLOAT","POINT").data.foreach_set("value",[x[j] for x in masks])
    md.polygons.foreach_set("use_smooth",[True]*len(md.polygons))
    if mat:md.materials.append(mat)
    return ob

def simple(name,col,rough,metal=0.):
    m=bpy.data.materials.new(name);m.use_nodes=True;m.diffuse_color=(*col,1)
    p=m.node_tree.nodes.get("Principled BSDF");p.inputs["Base Color"].default_value=(*col,1);p.inputs["Roughness"].default_value=rough;p.inputs["Metallic"].default_value=metal
    return m

def baseline():
    """A plausible fast native workflow, not an intentionally incorrect material."""
    m=simple("A | Studio procedural copper",(.71,.33,.15),.4)
    t=m.node_tree;t.nodes.clear();g=Graph(t)
    p=g.node("ShaderNodeTexCoord","Local meter texture").outputs["Object"]
    cl=g.noise(p,37.,4.,"Single multiscale color weathering field",.70,.33)
    grit=g.noise(p,630.,3.,"Surface texture")
    ox=g.remap(cl,.44,.77,label="Surface color coverage",smooth=True)
    green=g.remap(cl,.59,.86,label="Local heavier coating",smooth=True)
    cu=g.bsdf((.79,.405,.188,1),g.remap(grit,.21,.79,.28,.44),1.,g.bump(grit,.00014,.36,"Fine texture"),"Copper")
    brown=g.bsdf((.075,.032,.015,1),g.remap(grit,.21,.79,.46,.63),0.,g.bump(grit,.00014,.36,"Fine texture"),"Oxide")
    gf=g.bsdf((.060,.172,.125,1),g.remap(grit,.21,.79,.66,.79),0.,g.bump(grit,.00014,.36,"Fine texture"),"Copper salts")
    o=g.node("ShaderNodeOutputMaterial","Output")
    g.put(g.mix(green,g.mix(ox,cu,brown,"Oxide cover"),gf,"Mineral crust"),o.inputs["Surface"]);g.layout(o)
    return m

def lathe(name, profile, mat, x=0., y=0., phase=0., hexamt=0., stress=.00018, n=192):
    verts=[];faces=[];masks=[]
    for j,(r,z,sl,wr) in enumerate(profile):
        for k in range(n):
            a=k*2*pi/n;x1=r*cos(a);y1=r*sin(a)
            val=noise_vector(Vector((x1*213.3,y1*213.3,z*135.6)),noise_basis="PERLIN_ORIGINAL")[0]
            square=1/max(.75,cos((a+pi/6)%(pi/3)-pi/6))
            rr=r*(1+(square-1)*hexamt)+stress*(val+.44*sin(7*a+phase))
            expm=.38*max(0,cos(a-2.1))**3+.48*max(0,cos(a-4.31))**8
            wrm=wr*(.83+.17*cos(2*a+phase))
            slm=sl*(.66+.22*cos(3*a+phase)+.12*sin(11*a+phase))
            verts.append((rr*cos(a),rr*sin(a),z+stress*.42*val));masks.append((slm,wrm,expm))
        if j:
            for k in range(n):
                a=(j-1)*n+k;b=(j-1)*n+(k+1)%n
                faces.append((a,b,b+n,a+n))
    faces.extend([tuple(reversed(range(n))),tuple(range((len(profile)-1)*n,len(profile)*n))])
    ob=mesh(name,verts,faces,masks,mat); ob.location=(x,y,0.);return ob

def aim(o,xyz):
    o.rotation_euler=(Vector(xyz)-o.location).to_track_quat("-Z","Y").to_euler()

def slab(size,loc,mat,bevel=.0005):
    bpy.ops.mesh.primitive_cube_add(size=1,location=loc)
    o=bpy.context.object;o.dimensions=size
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    o.data.materials.append(mat);b=o.modifiers.new("Machined / cut edges","BEVEL");b.width=bevel;b.segments=4
    n=o.modifiers.new("Reference normals","WEIGHTED_NORMAL");n.keep_sharp=True
    return o

def area(name,loc,target,power,siz,col,sy=None):
    d=bpy.data.lights.new(name,"AREA");d.energy=power;d.color=col;d.shape="DISK" if sy is None else "RECTANGLE";d.size=siz
    if sy is not None:d.size_y=sy
    ob=bpy.data.objects.new(name,d);bpy.context.collection.objects.link(ob);ob.location=loc;aim(ob,target);return ob

def camera(name,where,target,lens=55):
    d=bpy.data.cameras.new(name);d.lens=lens;d.clip_start=.004
    o=bpy.data.objects.new(name,d);bpy.context.collection.objects.link(o);o.location=where;aim(o,target);return o

def font(name,raw,size,loc,mat,rot=0):
    curve=bpy.data.curves.new(name,"FONT");curve.body=raw;curve.align_x="CENTER";curve.size=size;curve.extrude=.000028;curve.bevel_depth=.000013;curve.materials.append(mat)
    ob=bpy.data.objects.new(name,curve);bpy.context.collection.objects.link(ob);ob.location=loc;ob.rotation_euler=(pi/2,0,rot);return ob

def bevel_path(name,pts,r,mat):
    d=bpy.data.curves.new(name,"CURVE");d.dimensions="3D";d.bevel_depth=r;d.bevel_resolution=3
    s=d.splines.new("POLY");s.points.add(len(pts)-1)
    for p,q in zip(s.points,pts):p.co=(*q,1.)
    d.materials.append(mat);o=bpy.data.objects.new(name,d);bpy.context.collection.objects.link(o);return o

def build(transfer=False):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s=bpy.context.scene;s.unit_settings.system="METRIC";s.render.engine="CYCLES";s.cycles.device="CPU";s.cycles.seed=37
    s.cycles.use_denoising=True;s.cycles.adaptive_threshold=.035;s.cycles.max_bounces=7
    s.render.image_settings.file_format="PNG";s.render.image_settings.color_mode="RGB";s.view_settings.view_transform="AgX"
    s.render.film_transparent=False;s.render.use_compositing=False
    bpy.context.preferences.filepaths.save_version=0
    s.world=bpy.data.worlds.new("Controlled workshop fill");s.world.use_nodes=True;s.world.node_tree.nodes["Background"].inputs[0].default_value=(.51,.59,.68,1)
    s.world.node_tree.nodes["Background"].inputs[1].default_value=.16
    s.render.threads_mode="FIXED";s.render.threads=3
    A=baseline();B=make_layered_copper(aging=.69)
    dark=simple("Blackened steel | identification lettering and screws",(.045,.036,.024),.42,.65)
    iron=simple("Neutral worn iron | feet",(.17,.158,.142),.51,.89)
    black=simple("Bakelite insulator",(.024,.016,.012),.62)
    silt=simple("Dense slate | matte support",(.055,.065,.068),.84)
    t=silt.node_tree;g=Graph(t);p=g.node("ShaderNodeNewGeometry","Slate metric coordinates").outputs["Position"]
    n=g.noise(p,31,6,"Stone deposition",.73,.47);f=g.noise(p,630,3,"Fine powdered finish")
    red=g.color(n,[(.26,(.037,.049,.051)),(.74,(.101,.103,.100)),(.52,(.047,.052,.054))],"Slate variation")
    g.put(red,t.nodes.get("Principled BSDF").inputs["Base Color"]);g.put(g.bump(f,.00035,.60,"Slate grains"),t.nodes.get("Principled BSDF").inputs["Normal"])
    floor=slab((3.4,3.2,.024),(0,0,-.013),silt,.003);floor.name="Workshop slate and contact plane"
    if transfer:
        profile=[(.030,.000,0.,0.),(.033,.002,.25,0.),(.033,.005,.42,0.),(.039,.013,.30,.08),(.058,.022,.12,.05),(.086,.037,0.,.06),(.097,.044,.02,.14),(.102,.050,.10,.83),(.103,.054,.11,.91),(.101,.058,.18,.74),(.098,.056,.18,.18),(.087,.041,.28,.08),(.068,.031,.44,.04),(.050,.018,.82,0.),(.029,.016,.90,0.),(.004,.016,1.,0.)]
        hero=lathe("Transfer | spun collector dish",profile,A,phase=1.07,stress=.00057)
        area("Broad sun through workshop glass",(-.22,-.28,.43),(0,0,.03),7.,.28,(1.,.90,.78),.17)
        area("Cool grazing strip",(.26,.06,.115),(0,0,.04),5.,.28,(.73,.85,1.),.041)
        cams=[camera("Transfer",(.156,-.305,.194),(0,0,.035),60)]
    else:
        # 26 cm, mechanically spun copper condensate trap. Ring rolls and weld lands are real geometry.
        profile=[(.095,.003,.26,0.),(.106,.004,.07,.19),(.110,.006,.14,.28),(.112,.010,.67,.08),(.110,.013,.68,0.),(.096,.016,.82,0.),(.094,.020,.92,0.),(.095,.024,.61,0.),(.100,.027,.39,.42),(.103,.032,.32,.32),(.105,.038,.08,.08),(.109,.060,0.,.04),(.112,.087,0.,0.),(.113,.110,0.,0.),(.114,.132,0.,0.),(.113,.152,0.,.02),(.111,.172,0.,.07),(.107,.186,.02,.14),(.102,.199,.27,.17),(.098,.207,.50,.18),(.097,.211,.73,.07),(.099,.213,.62,.07),(.102,.216,.62,.13),(.103,.220,.43,.69),(.103,.223,.38,.82),(.100,.227,.30,.69),(.096,.229,.46,.20),(.093,.229,.59,.06),(.091,.232,.27,.03),(.086,.237,.07,0.),(.073,.246,.0,.08),(.055,.250,.22,.26),(.035,.252,.23,.19),(.033,.254,.65,.07),(.030,.255,.72,.06),(.028,.256,.62,.24),(.001,.256,.0,.01)]
        hero=lathe("Copper condensate trap | spun shell, base ring and beaded lid",profile,A,phase=.83,stress=.00047)
        for ang in [0.,pi/2,pi,1.5*pi]:
            x=.084*cos(ang);y=.084*sin(ang)
            o=lathe("Cast foot",[(.018,.001,0.,0.),(.020,.003,0.,0.),(.020,.008,0.,.0),(.018,.009,0.,0.)],iron,x,y,n=48)
        pad=[(.027,.254,.84,0.),(.029,.257,.60,.18),(.025,.259,.46,0.),(.021,.260,.53,0.),(.023,.264,.46,.20),(.023,.272,.16,.67),(.022,.274,.09,.81),(.019,.277,.19,.89),(.014,.278,.25,.55)]
        top=lathe("Copper neck | hand-worn hex",pad,A,hexamt=.80,n=96)
        lathe("Sealed plug and bakelite gasket",[(.017,.276,0.,0.),(.018,.279,0.,0.),(.018,.284,0.,0.),(.017,.286,0.,0.),(.001,.286,0.,0.)],black,n=96)
        # Hollow outlet flange and conspicuous service hex. Lathe Z becomes the pipe axis.
        port=[(.030,-.006,.82,0.),(.033,-.003,.73,0.),(.037,.001,.81,0.),(.036,.006,.79,.13),(.031,.009,.54,.23),(.030,.013,.41,.14),(.027,.021,.24,.13),(.026,.024,.37,.06),(.026,.039,.39,.06),(.025,.043,.39,.37),(.025,.046,.33,.74),(.026,.049,.32,.84),(.026,.055,.27,.83),(.025,.058,.28,.71),(.023,.060,.28,.69),(.020,.060,.24,.18),(.019,.058,.25,.22),(.019,.031,.58,.03),(.017,.022,.48,0.),(.0001,.018,.79,0.)]
        flange=lathe("Copper outlet | brazed joint and hollow pipe flange",port,A,hexamt=.71,n=128)
        flange.location=(.108,.0,.069);flange.rotation_euler=(0.,pi/2,0.)
        # Position data is defined in gravity-aligned local meters even for the rotated port.
        ca=flange.data.attributes.new("sd_copper_position","FLOAT_VECTOR","POINT")
        mx=flange.rotation_euler.to_matrix();ca.data.foreach_set("vector",[x for v in flange.data.vertices for x in mx @ v.co])
        # Credible stamped identification plate and brass rivets; both arms use identical ancillary materials.
        plate=simple("Etched identification plate",(.35,.27,.14),.45,.89)
        mid=slab((.084,.0027,.035),(0,-.114,.129),plate,.001);mid.name="Small stamped data plate"
        for x in (-.037,.037):
            riv=lathe("Plate rivet",[(.0024,0.,0.,0.),(.0027,.0006,0.,0.),(.0023,.0013,0.,0.),(.0001,.0015,0.,0.)],dark,n=24)
            riv.location=(x,-.116,.129);riv.rotation_euler=(pi/2,0.,0.)
        font("Stencil / maker","WATER WORKS",.0071,(0.,-.116,.132),dark)
        font("Stencil / type","CONDENSATE   N° 24",.0044,(0.,-.116,.122),dark)
        # Context: one cast-metal and one seal layer visible at the shell base.
        for a0 in [-2.6,-.78]:
            bevel_path("Soldered bottom lap",[(.101*cos(a),.101*sin(a),.022+.00033*sin(55*a)) for a in [a0+j*.009 for j in range(57)]],.0007,iron)
        area("Broad cool overhead skylight",(-.26,-.32,.50),(0,0,.13),10.5,.28,(.86,.93,1.),.23)
        area("Right grazing workshop strip",(.39,-.14,.25),(0,0,.14),7.5,.37,(1.,.86,.70),.065)
        area("Back strip",(-.05,.28,.40),(0,0,.14),10.0,.30,(.78,.88,1.),.095)
        cams=[camera("Hero",(.348,-.548,.322),(.018,0,.141),47),camera("GrazingClose",(-.218,-.319,.246),(-.023,-.077,.173),77)]
    s.camera=cams[0]
    return s,[o for o in s.objects if o.type=="MESH" and A.name in o.data.materials],A,B,cams

def main():
    ap=argparse.ArgumentParser();ap.add_argument("--out",required=True);ap.add_argument("--stage",choices=("preview","final"),default="preview");ap.add_argument("--transfer",action="store_true");ap.add_argument("--optix",action="store_true");ap.add_argument("--build-only",action="store_true")
    args=ap.parse_args(sys.argv[sys.argv.index("--")+1:]);out=Path(args.out).resolve();out.mkdir(parents=True,exist_ok=True)
    t0=time.perf_counter();s,heroes,ma,mb,cameras=build(args.transfer); prefix="transfer" if args.transfer else "housing"
    if any(out.glob(prefix+"-*")):
        raise SystemExit(f"Choose a fresh output path for {prefix}; preserve previous evidence: {out}")
    stage={"preview":(488,374,12),"final":(970,742,64)};s.render.resolution_x,s.render.resolution_y,s.cycles.samples=stage[args.stage];s.render.resolution_percentage=100
    active=[("Host processor","CPU")]
    if args.optix:
        pref=bpy.context.preferences.addons["cycles"].preferences;pref.compute_device_type="OPTIX";pref.refresh_devices()
        for d in pref.devices:d.use=(d.type=="OPTIX")
        active=[(d.name,d.type) for d in pref.devices if d.use]
        assert active and all(kind=="OPTIX" for _,kind in active)
        print("RENDER DEVICE",active,flush=True)
        s.cycles.device="GPU"
    events=[]
    port=next((o for o in heroes if o.name.startswith("Copper outlet")),None)
    mport=make_layered_copper("Weathered copper | gravity-aligned outlet",aging=.69,position_attribute="sd_copper_position") if port else None
    print("AUTHORED",round(time.perf_counter()-t0,3),prefix,len(heroes),flush=True)
    for arm,m in [("A",ma),("B",mb)]:
        for ob in heroes:ob.data.materials[0]=mport if m==mb and ob==port else m
        s.camera=cameras[0]
        if args.stage=="final" or args.build_only:bpy.ops.wm.save_as_mainfile(filepath=str(out/f"{prefix}-{arm}.blend"),compress=True)
        if args.build_only:continue
        for ca in cameras:
            s.camera=ca;s.render.filepath=str(out/f"{prefix}-{arm}-{ca.name}.png")
            t=time.perf_counter();bpy.ops.render.render(write_still=True)
            events.append(dict(arm=arm,camera=ca.name,file=Path(s.render.filepath).name,seconds=round(time.perf_counter()-t,4),device="OptiX" if args.optix else "Cycles CPU",stage=args.stage,active=active))
            (out/f"{prefix}-renders.json").write_text(json.dumps(events,indent=2))
    print("FINISHED",round(time.perf_counter()-t0,3),flush=True)

if __name__=="__main__":main()