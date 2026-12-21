"""Scene-linear procedural surfaces in object metres. No file textures."""
import bpy
from math import pi


def finish(name,part,axis,settings,palette):
    wood=name in ('walnut','oak')
    cloth=part in ('Spine','Linen case','Pleated silk')
    glazed=name in ('jade','ivory') and not cloth
    metal=name=='brass'
    leaf=name in ('leaf','sage') and part in ('Blade','Midrib','Stem')
    contact=part in ('Pulled handle','Finial','Lid','Cord','Spine','Lip','Stopper','Collar')
    key=name+' / '+('timber '+str(axis) if wood else 'weave' if cloth else 'plant' if leaf else 'finish')
    if contact and settings['condition']=='handled':
        key+=' touched'
    if key in bpy.data.materials:
        return bpy.data.materials[key]
    mat=bpy.data.materials.new(key)
    mat.use_nodes=True
    tree=mat.node_tree
    link=tree.links.new
    p=tree.nodes.get('Principled BSDF')
    out=tree.nodes.get('Material Output')
    c=palette[name]
    mat.diffuse_color=(*c,1)
    nodes=[]
    def node(typ,label=''):
        n=tree.nodes.new('ShaderNode'+typ)
        n.label=label
        nodes.append(n)
        return n
    def put(socket,value):
        if hasattr(value,'node'):
            link(value,socket)
        else:
            socket.default_value=value
    def op(kind,x,y=0,vector=False,label=''):
        n=node('VectorMath' if vector else 'Math',label)
        n.operation=kind
        put(n.inputs[0],x)
        put(n.inputs[1],y)
        return n.outputs[0]
    def mul(x,y):
        return op('MULTIPLY',x,y)
    def add(x,y):
        return op('ADD',x,y)
    def noise(v,scale,label,detail=3):
        n=node('TexNoise',label)
        put(n.inputs[0],v)
        n.inputs['Scale'].default_value=scale
        n.inputs['Detail'].default_value=detail
        return n.outputs['Fac']
    def ramp(value,stops,label):
        n=node('ValToRGB',label)
        link(value,n.inputs[0])
        stops0=n.color_ramp.elements
        for i,(pos,f) in enumerate(stops):
            e=stops0[i] if i<2 else stops0.new(pos)
            e.position=pos
            e.color=(*(v*f for v in c),1)
        return n.outputs[0]
    coord=node('TexCoord')
    point=coord.outputs['Object']
    random=node('ObjectInfo').outputs['Random']
    strength=settings['variation']
    phase=mul(random,strength)
    xyz=op('ADD',point,op('MULTIPLY',phase,(.83,.147,.064),True),True)
    rough=.54
    micro=noise(xyz,420,'Fine structure',2)
    height=micro
    relief=.000045
    if wood:
        # Cut a solid growth cylinder, with axis parallel to the longest dimension.
        v=node('VectorRotate','Saw direction')
        v.rotation_type='EULER_XYZ'
        v.inputs['Rotation'].default_value=[(0,0,0),(0,0,pi/2),(0,pi/2,0)][axis]
        link(point,v.inputs['Vector'])
        local=v.outputs[0]
        cross=op('ADD',local,op('MULTIPLY',phase,(.32,.117,.045),True),True)
        cross=op('ADD',cross,(0,-.053,.026),True)
        radial=op('MULTIPLY',cross,(0,1,1),True)
        length=node('VectorMath','Distance to pith')
        length.operation='LENGTH'
        link(radial,length.inputs[0])
        figure=noise(op('MULTIPLY',cross,(.59,1,1),True),8,'Slow figure',3)
        radius=add(length.outputs['Value'],mul(figure,.024))
        band=op('FRACT',mul(radius,1000/settings['grain_mm']))
        fibers=op('MULTIPLY',cross,(.037,1,1),True)
        streak=noise(fibers,115,'Fibres',4)
        pore=noise(fibers,1250,'Vessels',2)
        pits=op('MAXIMUM',0,add(.39,mul(pore,-1)))
        tone=add(add(mul(figure,.56),mul(streak,.44)),mul(phase,.145))
        late=op('POWER',band,4)
        tone=add(tone,mul(late,-.115))
        tone=add(tone,mul(pits,-.86))
        normal=node('VectorTransform','Local surface normal')
        normal.vector_type='NORMAL'
        normal.convert_from='WORLD'
        normal.convert_to='OBJECT'
        link(node('NewGeometry').outputs['Normal'],normal.inputs[0])
        split=node('SeparateXYZ')
        link(normal.outputs[0],split.inputs[0])
        end=op('POWER',op('ABSOLUTE',split.outputs[axis]),6)
        tone=add(tone,mul(end,-.12))
        rough=add(add(.322,mul(streak,.142)),add(mul(pits,.41),mul(end,.14)))
        height=add(mul(streak,.25),add(mul(late,.13),mul(pits,-1.5)))
        relief=.00013
        color=ramp(tone,[(.17,.18),(.43,.53),(.65,1.08),(.86,1.37)],'Heartwood and latewood')
    else:
        pigment=noise(xyz,16,'Pigment',4)
        tone=add(mul(pigment,.83),mul(phase,.17))
        if glazed:
            attr=node('Attribute','Thrown glaze depth')
            attr.attribute_name='pool'
            tone=add(tone,mul(attr.outputs['Fac'],-.29))
            rough=add(.105,mul(micro,.095))
            p.inputs['Coat Weight'].default_value=.42
            p.inputs['Coat Roughness'].default_value=.106
            relief=.000022
        if metal:
            p.inputs['Metallic'].default_value=1
            p.inputs['Anisotropic'].default_value=.53
            tangent=node('Tangent','Spun polish')
            tangent.direction_type='RADIAL'
            tangent.axis='Z'
            link(tangent.outputs[0],p.inputs['Tangent'])
            rough=add(.185,mul(pigment,.13))
            height=noise(op('MULTIPLY',xyz,(.04,.04,1),True),1450,'Buff marks',2)
            relief=.000017
        if cloth:
            p.inputs['Sheen Weight'].default_value=.2
            rough=.69
            waves=[]
            for direction in ('X','Z' if part!='Linen case' else 'Y'):
                wave=node('TexWave','Thread '+direction)
                wave.bands_direction=direction
                wave.inputs['Scale'].default_value=365
                link(point,wave.inputs['Vector'])
                waves.append(wave.outputs[0])
            height=add(mul(micro,.45),mul(mul(*waves),.55))
            relief=.000075
        if name=='linen':
            p.inputs['Emission Color'].default_value=(1,.42,.13,1)
            layer=node('SeparateXYZ','Distance from bulb')
            link(coord.outputs['Generated'],layer.inputs[0])
            falloff=node('ValToRGB','Bulb through fabric')
            falloff.color_ramp.elements[0].color=(1,.32,.058,1)
            falloff.color_ramp.elements[1].color=(.47,.13,.033,1)
            falloff.color_ramp.elements.new(.44).color=(1,.55,.205,1)
            link(layer.outputs['Z'],falloff.inputs[0])
            link(falloff.outputs['Color'],p.inputs['Emission Color'])
            p.inputs['Emission Strength'].default_value=1.6
        if name=='coffee':
            rough=.09
            relief=.000006
        if name=='citrus':
            rough=add(.33,mul(micro,.19))
            pore=node('TexVoronoi','Oil glands')
            pore.feature='F1'
            pore.inputs['Scale'].default_value=810
            link(xyz,pore.inputs[0])
            height=op('MINIMUM',pore.outputs[0],.32)
            relief=.00021
            p.inputs['Subsurface Weight'].default_value=.055
            p.inputs['Subsurface Scale'].default_value=.001
        if name=='citrus':
            tone=add(mul(tone,.51),add(mul(micro,.72),mul(height,-.46)))
            relief=.00046
        if contact and settings['condition']=='handled':
            rough=add(rough,mul(pigment,-.082))
            tone=add(tone,mul(pigment,-.07))
        color=ramp(tone,[(.09,.28 if glazed or leaf else .72),(.86,1.22 if glazed or leaf else 1.06)],'Pigment range')
    if name=='citrus':
        # Green shoulder and oil glands over uneven orange flesh.
        sep=node('SeparateXYZ','Peel height')
        link(coord.outputs['Generated'],sep.inputs[0])
        shift=op('POWER',sep.outputs['Z'],9)
        pigment_mix=node('ValToRGB','Ripeness and oil glands')
        pale=pigment_mix.color_ramp.elements[0]
        deep=pigment_mix.color_ramp.elements[1]
        pale.position=.18
        pale.color=(.56,.062,.001,1)
        deep.position=.77
        deep.color=(1,.285,.009,1)
        link(add(tone,mul(shift,.17)),pigment_mix.inputs[0])
        color=pigment_mix.outputs[0]
    put(p.inputs['Base Color'],color)
    put(p.inputs['Roughness'],rough)
    bump=node('Bump','Micro relief in metres')
    bump.inputs['Strength'].default_value=.38
    bump.inputs['Distance'].default_value=relief
    put(bump.inputs['Height'],height)
    link(bump.outputs[0],p.inputs['Normal'])
    if leaf or name=='linen':
        thin=node('BsdfTranslucent','Thin sheet scatter')
        put(thin.inputs[0],color)
        mix=node('MixShader')
        mix.inputs[0].default_value=.28 if leaf else .19
        link(p.outputs[0],mix.inputs[1])
        link(thin.outputs[0],mix.inputs[2])
        link(mix.outputs[0],out.inputs[0])
    # Arrange by dependency rather than stacking a graph at the origin.
    columns={}
    depths={}
    for n in nodes+[p]:
        if n==p:
            continue
        depth=max([depths.get(l.from_node,0) for i in n.inputs for l in i.links] or [0])+1
        depths[n]=depth
        columns.setdefault(depth,[]).append(n)
    for d,group in columns.items():
        for i,n in enumerate(group):
            n.location=((d-max(columns)-2)*275,400-i*570)
    for n in nodes:
        if n.type=='MIX_SHADER':
            n.location=(320,70)
            out.location=(555,70)
    return mat
