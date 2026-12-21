"""Optional native height/noise wet-bank transition. No simulation or external assets."""
import math


def build_bank_material(name, *, datum_m, transition_m, noise_relief_m=.034):
    """Return an editable, unattached Cycles material for a world-horizontal water datum."""
    import bpy

    args=(datum_m,transition_m,noise_relief_m)
    if (not all(type(v) in (int,float) and math.isfinite(v) for v in args)
            or not .009 <= transition_m <= 1. or not 0<=noise_relief_m<=transition_m):
        raise ValueError('Use metres: transition .009..1 and noise relief no greater than transition')
    m=bpy.data.materials.new(name)
    m.use_nodes=True
    n=m.node_tree.nodes
    k=m.node_tree.links.new
    bs=n.get('Principled BSDF')
    geom=n.new('ShaderNodeNewGeometry')
    xyz=n.new('ShaderNodeSeparateXYZ')
    k(geom.outputs['Position'],xyz.inputs[0])

    def scalar(op,a,b):
        nd=n.new('ShaderNodeMath')
        nd.operation=op
        for i,v in enumerate((a,b)):
            if isinstance(v,(int,float)):
                nd.inputs[i].default_value=v
            else:
                k(v,nd.inputs[i])
        return nd.outputs[0]

    def noise(scale,detail):
        node=n.new('ShaderNodeTexNoise')
        node.inputs['Scale'].default_value=scale
        node.inputs['Detail'].default_value=detail
        k(geom.outputs['Position'],node.inputs['Vector'])
        return node.outputs['Fac']

    z=scalar('SUBTRACT',xyz.outputs['Z'],datum_m)
    dz=scalar('MULTIPLY',scalar('SUBTRACT',noise(5.,3.),.5),2*noise_relief_m)
    wet_to_dry=scalar('DIVIDE',scalar('ADD',z,dz),transition_m)
    ramp=n.new('ShaderNodeValToRGB')
    ramp.color_ramp.interpolation='EASE'
    dark,dry=ramp.color_ramp.elements
    dark.color=(.066,.069,.045,1.)
    dry.color=(.154,.15,.094,1.)
    middle=ramp.color_ramp.elements.new(.46)
    middle.color=(.106,.092,.063,1.)
    k(wet_to_dry,ramp.inputs[0])
    mineral=noise(42.,3.5)
    micro=scalar('ADD',.68,scalar('MULTIPLY',mineral,.61))
    shade=n.new('ShaderNodeMixRGB')
    shade.blend_type='MULTIPLY';shade.inputs[0].default_value=1.
    k(ramp.outputs[0],shade.inputs[1]);k(micro,shade.inputs[2])
    k(shade.outputs[0],bs.inputs['Base Color'])
    range_=n.new('ShaderNodeMapRange')
    range_.clamp=True
    range_.inputs['To Min'].default_value=.47
    range_.inputs['To Max'].default_value=.88
    k(wet_to_dry,range_.inputs['Value'])
    k(range_.outputs[0],bs.inputs['Roughness'])
    bump=n.new('ShaderNodeBump')
    bump.inputs['Distance'].default_value=.012
    bump.inputs['Strength'].default_value=.36
    k(mineral,bump.inputs['Height']);k(bump.outputs[0],bs.inputs['Normal'])
    m['world_water_datum_m']=datum_m
    m['transition_m']=transition_m
    return m
