"""Editable, metric copper/patina stack for trusted native Blender scenes (4.2+).

Call make_layered_copper() inside bpy; no install, downloads, baked maps or geometry edits.
Object coordinates are used by default; apply object scale or choose a physically
scaled object coordinate transform. Optional point/face float attributes in [0,1]
may be used: sd_copper_seam, sd_copper_wear, sd_copper_exposure.
"""
import bpy

GROUP_NAME = "Studio3D | Copper weathering v1"
ATTRS = ("sd_copper_seam", "sd_copper_wear", "sd_copper_exposure")


class Graph:
    def __init__(self, tree):
        self.t = tree

    def node(self, typ, title):
        n = self.t.nodes.new(typ)
        n.label = title
        return n

    def put(self, val, inp):
        if hasattr(val, "node"):
            self.t.links.new(val, inp)
        else:
            inp.default_value = val

    def math(self, op, a, b=0.0, label=""):
        n = self.node("ShaderNodeMath", label or op.replace("_", " ").title())
        n.operation = op
        self.put(a, n.inputs[0])
        self.put(b, n.inputs[1])
        return n.outputs[0]

    def vec(self, op, a, b, label):
        n = self.node("ShaderNodeVectorMath", label)
        n.operation = op
        self.put(a, n.inputs[0])
        self.put(b, n.inputs[1])
        return n.outputs[0]

    def noise(self, p, scale, detail, label, rough=.67, distortion=0.):
        n = self.node("ShaderNodeTexNoise", label)
        self.put(p, n.inputs["Vector"])
        self.put(scale, n.inputs["Scale"])
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = rough
        n.inputs["Distortion"].default_value = distortion
        return n.outputs["Fac"]

    def remap(self, val, a, b, lo=0.0, hi=1.0, label="", smooth=False):
        n = self.node("ShaderNodeMapRange", label or "Bounded remap")
        n.clamp = True
        n.interpolation_type = "SMOOTHSTEP" if smooth else "LINEAR"
        for k, v in [("Value", val), ("From Min", a), ("From Max", b), ("To Min", lo), ("To Max", hi)]:
            self.put(v, n.inputs[k])
        return n.outputs[0]

    def color(self, v, stops, label):
        n = self.node("ShaderNodeValToRGB", label)
        r = n.color_ramp
        for i, (x, rgb) in enumerate(stops):
            el = r.elements[i] if i < 2 else r.elements.new(x)
            el.position = x
            el.color = (*rgb, 1.)
        self.put(v, n.inputs[0])
        return n.outputs[0]

    def bump(self, height, distance, strength, label, normal=None, invert=False):
        n = self.node("ShaderNodeBump", label)
        n.invert = invert
        self.put(height, n.inputs["Height"])
        self.put(distance, n.inputs["Distance"])
        self.put(strength, n.inputs["Strength"])
        if normal:
            self.put(normal, n.inputs["Normal"])
        return n.outputs[0]

    def bsdf(self, c, r, metal, normal, label):
        n = self.node("ShaderNodeBsdfPrincipled", label)
        for k,v in [("Base Color", c), ("Roughness", r), ("Metallic", metal), ("Normal", normal)]:
            self.put(v, n.inputs[k])
        return n.outputs[0]

    def mix(self, f, a, b, label):
        n = self.node("ShaderNodeMixShader", label)
        for i,v in enumerate((f,a,b)):
            self.put(v,n.inputs[i])
        return n.outputs[0]

    def layout(self, out):
        depths = {}
        def visit(n, depth):
            if depth <= depths.get(n, -1):
                return
            depths[n] = depth
            for socket in n.inputs:
                for link in socket.links:
                    visit(link.from_node, depth+1)
        visit(out, 0)
        cols={}
        for n,d in sorted(depths.items(),key=lambda v:v[1]):
            y=cols.get(d,0)
            n.location=(-d*245,-y)
            n.width=195
            cols[d]=y+(355 if n.type in {"BSDF_PRINCIPLED","TEX_NOISE","VALTORGB","MAP_RANGE","TEX_VORONOI"} else 218)


def build_weathering_group():
    group = bpy.data.node_groups.get(GROUP_NAME)
    if group and group.get("studio3d_material_contract") == 1:
        return group
    group = bpy.data.node_groups.new(GROUP_NAME, "ShaderNodeTree")
    group["studio3d_material_contract"]=1
    group.description="Three separate BSDFs. Causes of oxidation and salts are editable outside the asset."
    def pin(name, kind, description, default=None, bounds=None):
        p=group.interface.new_socket(name=name,in_out="INPUT",socket_type=kind)
        p.description=description
        if default is not None:p.default_value=default
        if bounds:p.min_value,p.max_value=bounds
    pin("Position in meters","NodeSocketVector","Local 3D coordinates, Z aligned with gravity.")
    for name, desc, default, bounds in [
        ("Seam","0 none; 1 moisture-retaining joint.",0.,(0,1)),
        ("Wear","0 absent; 1 repeatedly touched or abraded.",0.,(0,1)),
        ("Exposure","Optional positive runoff/condensation bias.",0.,(0,1)),
        ("Aging","Controls coating area, never copper IOR.",.59,(0,1)),
        ("Scale","Feature frequency multiplier; 1 uses nominal metric scale.",1.,(.05,20)),
        ("Relief","Multiplier on physical bump depths only.",1.,(0,4)),
    ]:pin(name,"NodeSocketFloat",desc,default,bounds)
    for name, typ in [("Surface", "NodeSocketShader"),("Oxide Mask","NodeSocketFloat"),("Patina Mask","NodeSocketFloat")]:
        group.interface.new_socket(name=name,in_out="OUTPUT",socket_type=typ)
    g=Graph(group); i=g.node("NodeGroupInput","Causal controls").outputs;o=g.node("NodeGroupOutput","BSDF and optional diagnostics")
    add=lambda a,b,label="":g.math("ADD",a,b,label)
    mul=lambda a,b,label="":g.math("MULTIPLY",a,b,label)
    sub=lambda a,b,label="":g.math("SUBTRACT",a,b,label)
    p=g.vec("MULTIPLY",i["Position in meters"],i["Scale"],"Scale geometry coordinates, not bump strength")
    # Smaller in vertical direction in scaled coordinate => long streaks moving down the object.
    runoff=g.vec("MULTIPLY",p,(1.0,1.0,.18),"Gravity-directed flow field")
    coarse=g.noise(p,32.,3.0,"Centimeters: broken chemistry islands",distortion=.42)
    flow=g.noise(runoff,70.,3.4,"Centimeters: uneven wetting stripes",distortion=.50)
    grain=g.noise(p,540.,2.2,"Millimeters: diagnostic pores and deposits",rough=.73)
    micro=g.noise(p,1850.,2.2,"Submillimeter: sub-pixel mineral grains",rough=.62)
    brushed=g.vec("MULTIPLY",p,(1.0,1.0,4.6),"Cross-grain from spinning/forming the workpiece")
    brushed=g.noise(brushed,510.,2.5,"Directional forming marks",rough=.58)
    seam=mul(i["Seam"],.42,"Local joint retains moisture")
    wear=mul(i["Wear"],.50,"Contact removes surface coatings")
    exposure=mul(i["Exposure"],.22,"Asymmetric water exposure")
    age=mul(sub(i["Aging"],.50),.48)
    driver=sub(add(add(add(add(mul(coarse,.49),mul(flow,.34)),mul(grain,.17)),seam),add(exposure,age)),wear)
    ox=g.remap(driver,.455,.72,label="Compact oxide coverage",smooth=True)
    pat=g.remap(driver,.638,.90,label="Mineral crust coverage, above oxide",smooth=True)
    # Different microgeometry and BRDF response for each *layer*, no global metallic slider.
    copper_col=g.color(coarse,[(.23,(.42,.142,.053)),(.78,(.93,.547,.273)),(.50,(.73,.338,.147))],"Copper conductor reflectance (linear)")
    oxide_col=g.color(coarse,[(.26,(.044,.021,.012)),(.76,(.142,.057,.024)),(.49,(.075,.033,.016))],"Compact brown oxide (linear)")
    mineral_col=g.color(add(mul(coarse,.40),mul(grain,.60)),
        [(.29,(.019,.067,.053)),(.74,(.154,.317,.231)),(.48,(.037,.124,.09)),(.56,(.063,.193,.145))],"Dark-to-pale copper salt granules (linear)")
    copper_r=g.remap(grain,.20,.80,.28,.43,"Variable tool-finished copper roughness")
    oxide_r=g.remap(grain,.20,.80,.49,.73,"Brown oxide roughness")
    patina_r=g.remap(micro,.20,.80,.57,.88,"Rougher salt-crust roughness")
    copper_n=g.bump(mul(brushed,.67),mul(i["Relief"],.00010),.33,"100 μm max nominal scratch bump")
    oxide_n=g.bump(grain,mul(i["Relief"],.00018),.37,"180 μm max nominal oxide pit bump",copper_n,invert=True)
    patina_n=g.bump(micro,mul(i["Relief"],.00028),.46,"280 μm max nominal salt-crust bump",oxide_n)
    metal=g.bsdf(copper_col,copper_r,1.,copper_n,"Exposed copper substrate / conductor")
    oxs=g.bsdf(oxide_col,oxide_r,0.,oxide_n,"Compact dark oxide / dielectric")
    fro=g.bsdf(mineral_col,patina_r,0.,patina_n,"Rough green minerals / dielectric")
    g.put(g.mix(pat,g.mix(ox,metal,oxs,"Oxide covers copper"),fro,"Porous mineral crust covers oxide"),o.inputs["Surface"])
    g.put(ox,o.inputs["Oxide Mask"]);g.put(pat,o.inputs["Patina Mask"]);g.layout(o)
    return group


def make_layered_copper(name="Weathered copper | causal layers", aging=.59, detail_scale=1.0, relief=1.0, position_attribute=None):
    m=bpy.data.materials.new(name);m.use_nodes=True;m.diffuse_color=(.31,.17,.07,1.)
    t=m.node_tree;t.nodes.clear();g=Graph(t)
    o=g.node("ShaderNodeOutputMaterial","Surface output");nt=g.node("ShaderNodeGroup","Material authoring controls");nt.node_tree=build_weathering_group()
    coord=g.node("ShaderNodeTexCoord","Local object meters (apply scale first)")
    if position_attribute:
        position = g.node("ShaderNodeAttribute", "Authored gravity-aligned meter coordinates")
        position.attribute_name = position_attribute
        g.put(position.outputs["Vector"], nt.inputs["Position in meters"])
    else:
        g.put(coord.outputs["Object"],nt.inputs["Position in meters"])
    for attr, dest in zip(ATTRS,("Seam","Wear","Exposure")):
        src=g.node("ShaderNodeAttribute",attr);src.attribute_name=attr;g.put(src.outputs["Fac"],nt.inputs[dest])
    nt.inputs["Aging"].default_value=aging
    nt.inputs["Scale"].default_value=detail_scale
    nt.inputs["Relief"].default_value=relief
    g.put(nt.outputs["Surface"],o.inputs["Surface"]);g.layout(o)
    m.asset_mark()
    m.asset_data.description="Weathered copper, dielectric oxide and mineral crust. Editable in Blender, optional causal masks."
    return m