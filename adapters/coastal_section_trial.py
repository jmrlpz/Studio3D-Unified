from pathlib import Path
import argparse,sys,math,json,time
import bpy
from mathutils import Vector
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/"adapters"));sys.path.insert(0,str(ROOT))
from coastal_section_native import build,CoastalSection
ap=argparse.ArgumentParser();ap.add_argument("--out",required=True);ap.add_argument("--method",choices=("native","fracture","weathered"),required=True);ap.add_argument("--quality",choices=("master","runtime"),default="master");ap.add_argument("--seed",type=int,default=43);ap.add_argument("--shots",default="hero,shore,player,held");ap.add_argument("--glb",action="store_true");ap.add_argument("--corridor",action="store_true");ap.add_argument("--pier-base",type=float,default=-.14);ap.add_argument("--match-master-budget",action="store_true");ap.add_argument("--fine-master",action="store_true",help="denser native fracture sampling and angle-limited face smoothing; never use as a substitute for geometry QA")
args=ap.parse_args(sys.argv[sys.argv.index("--")+1:]);out=Path(args.out).resolve();out.mkdir(parents=True,exist_ok=False)
bpy.ops.wm.read_factory_settings(use_empty=True)
if args.corridor:
    from studio3d.coastal_section import Footing,SEATS,ServiceCorridor
    seats=tuple(Footing(q.xmin,q.xmax,q.ymin,q.ymax,args.pier_base) for q in SEATS)
    g=CoastalSection(seed=args.seed,footings=seats,inland=7.65,corridor=ServiceCorridor())
else:g=CoastalSection(seed=args.seed)
pack=build(g,args.method,args.quality,include_water=not args.corridor,mesh_budget=(320,112,38) if args.fine_master else (194,64,34) if args.match_master_budget else None)
if args.fine_master:
    mesh=pack["geology"].data
    for face in mesh.polygons:face.use_smooth=True
    mesh.set_sharp_from_angle(angle=math.radians(39.))
scene=bpy.context.scene;scene.unit_settings.system='METRIC'
def look(ob,to):ob.rotation_euler=(Vector(to)-ob.location).to_track_quat('-Z','Y').to_euler()
def sunlight():
    data=bpy.data.lights.new("Shared directional daylight",'SUN');data.energy=2.9;data.angle=.11;data.color=(1,.89,.74)
    ob=bpy.data.objects.new(data.name,data);scene.collection.objects.link(ob);ob.location=(-7,-9,7);look(ob,(0,0,0))
sunlight();world=bpy.data.worlds.new("Soft cool overcast fill");world.use_nodes=True;world.node_tree.nodes['Background'].inputs[0].default_value=(.39,.51,.66,1);world.node_tree.nodes['Background'].inputs[1].default_value=.59;scene.world=world
camd=bpy.data.cameras.new("ENV field witness");cam=bpy.data.objects.new(camd.name,camd);scene.collection.objects.link(cam);scene.camera=cam
shots={
'hero':((6.2,-13.2,2.1),(-.6,-2.5,-.45),40),
'shore':((-4.5,-7.0,-.95),(-.25,-2.75,-1.22),42),
'player':((1.4,.36,1.68),(-5.8,-4.35,-.89),34),
'held':((-7.2,-11.9,3.2),(1.3,-2.35,-.8),40)}
def camera(name):
    (cam.location,to,camd.lens)=shots[name];look(cam,to)
camera('hero')
scene.render.engine="CYCLES";scene.cycles.device="CPU";scene.cycles.samples=8;scene.cycles.use_denoising=True;scene.render.threads_mode="FIXED";scene.render.threads=1
scene.render.resolution_x=720;scene.render.resolution_y=420;scene.render.resolution_percentage=100;scene.render.image_settings.file_format="PNG"
scene.view_settings.view_transform="AgX";scene.view_settings.look="AgX - Medium High Contrast"
scene.render.film_transparent=False
scene["s3d_origin"]="authored independent metric coastal substrate; no external images or scene assets";scene["s3d_notes"]="Physical underside geometry and basal sample IDs; daylight is synthetic; water roughness and opacity uncalibrated."
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(out/"coastal.blend"),compress=True)
if args.glb:
    bpy.ops.object.select_all(action='DESELECT')
    for ob in pack["collection"].objects:ob.select_set(True)
    bpy.context.view_layer.objects.active=pack["geology"]
    # Export explicitly authored glTF fallback; do not export unsupported noise graphs as white placeholders.
    from coastal_section_native import _mat
    ob=pack["geology"]; src=ob.data.materials[0]; obw=pack["water"]; srcw=obw.data.materials[0] if obw else None
    attr=ob.data.color_attributes.new(name="CoastAlbedo",type="FLOAT_COLOR",domain="POINT")
    w=ob.data.attributes["s3d_wetness"].data; bed=ob.data.attributes["s3d_stratum"].data
    for i,vtx in enumerate(ob.data.vertices):
        v=.94+.09*math.sin(2*vtx.co.x+.46*vtx.co.z)+.12*bed[i].value
        wet=w[i].value
        attr.data[i].color=(.245*v*(1-.56*wet),.204*v*(1-.51*wet),.155*v*(1-.41*wet),1)
    ob.data.color_attributes.active_color=attr
    rt=_mat("Bedrock_glTF_vertex_albedo",(1.,1.,1.),.70)
    ob.data.materials[0]=rt
    if obw:obw.data.materials[0]=_mat("Nearshore_glTF",(.029,.115,.109),.20)
    bpy.ops.export_scene.gltf(filepath=str(out/"coastal.glb"),export_format="GLB",use_selection=True,export_materials="EXPORT",export_yup=True,export_vertex_color="ACTIVE")
    ob.data.materials[0]=src
    if obw:obw.data.materials[0]=srcw
# Runtime ground sampler uses native Z metres, masks water/missing/steep terrain; never return water as collision.
grid=[];step=.25;cols=round(g.length/step)+1;rows=round((g.inland+8)/step)+1
for j in range(rows):
    row=[]
    for i in range(cols):
        x=-g.length*.5+i*step;y=-8+j*step;h=pack["surface"](x,y)
        row.append(round(h[0],4) if h and h[0]>g.tide+.1 and h[1][2]>.65 else None)
    grid.append(row)
(out/"ground.json").write_text(json.dumps(dict(schema="s3d.environment.ground-grid.v1",axes="Blender XY,Z-up metres",origin_xy=[-g.length*.5,-8],step_m=step,rows_y=rows,cols_x=cols,tide_m=g.tide,heights_z_m=grid,notes="Null is unsafe or no dry, upward-facing rock. Do not bridge missing cells or infer walls from this grid. Test capsule clearance against authored collision."),separators=(",",":")))
report=pack["report"]
if g.corridor:
    c=g.corridor;hh=[]
    for j in range(95):
        for i in range(45):
            xy=(c.xmin+(c.xmax-c.xmin)*i/44,c.ymin+(c.ymax-c.ymin)*j/94)
            hit=pack["surface"](*xy)
            hh.append(None if not hit else hit[0])
    collision_vegetation_inside=0
    for ob in (pack['plants'],pack['scrub']):
        if ob is not None:collision_vegetation_inside+=sum(c.distance(v.co.x,v.co.y)<1e-7 for v in ob.data.vertices)
    report['corridor']={'xy_m':[c.xmin,c.xmax,c.ymin,c.ymax],'floor_z_m':-.035,'rock_upper_limit_m':c.top_limit,'samples':len(hh),'missing':hh.count(None),'highest_rock_m':max(v for v in hh if v is not None),'lowest_rock_m':min(v for v in hh if v is not None),'no_vegetation_vertices_in_route':collision_vegetation_inside==0,'vegetation_vertices_in_route':collision_vegetation_inside}
    if hh.count(None) or report['corridor']['highest_rock_m']>c.top_limit+.001 or collision_vegetation_inside:raise ValueError('Corridor intersects geometry or lacks sampled rock')
report["cameras"]={k:[list(v[0]),list(v[1]),v[2]] for k,v in shots.items()};report["capture_settings"]={"resolution":[720,420],"samples":8,"device":"Cycles CPU 1 thread","view":"AgX - Medium High Contrast"};report["terrain_supported_domain"]={"span_x":[-g.length/2,g.length/2],"sea_tide_m":g.tide,"inland_edge_y":g.inland,"closed_cut_surfaces_not_for_closeup":True};report["source"]="author-generated, no external photos or textures in .blend"
(out/"report.json").write_text(json.dumps(report,indent=2))
for name in args.shots.split(","):
    if not name:continue
    camera(name);scene.render.filepath=str(out/(name+".png"));bpy.ops.render.render(write_still=True)
print("COAST_REPORT",json.dumps(report))
