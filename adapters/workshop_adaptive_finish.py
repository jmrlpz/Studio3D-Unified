"""Editable, metre-scaled directional conductor treatment for the adaptive workshop."""
import math

_PREFIX = 'Brushed / '
_ASPECT = 16.0
_STRENGTH = .45
_BUMP_M = .0000012


def _check(ok, reason):
    if not ok:
        raise ValueError(reason)


def _consumer_ids(scene, material):
    return sorted(o.name for o in scene.objects if o.type=='MESH'
                  and any(slot.material==material for slot in o.material_slots))


def _target(scene, recipe):
    name=recipe['asset_id']
    obj=scene.objects.get(name)
    _check(obj and obj.type=='MESH' and len(obj.material_slots)==1, 'Need one mesh material slot')
    material=obj.material_slots[0].material
    _check(material and material.users==1 and _consumer_ids(scene,material)==[name],
           'Finish refuses a shared or missing material consumer')
    return material


def _vector(recipe):
    # Objects have had dimension scale applied to editable geometry. Local units are metres.
    pitch=recipe['spacing_m']
    return [1/(pitch*(_ASPECT if a==recipe['axis'] else 1)) for a in 'xyz']


def _rough_bounds(base):
    return max(.20,base-.06),min(.58,base+.06)


def _axis(recipe):
    return [float(a==recipe['axis']) for a in 'xyz']


def apply(scene, recipe):
    """Apply on a unique existing Principled material; never replace or share it."""
    material=_target(scene,recipe)
    nodes=material.node_tree.nodes
    links=material.node_tree.links
    shader=nodes.get('Principled BSDF')
    _check(shader and shader.inputs['Metallic'].default_value>=.9 and
           not any(n.name.startswith(_PREFIX) for n in nodes), 'Need an untreated conductor')
    rough=shader.inputs['Roughness'].default_value
    _check(.25<=rough<=.55, 'Conductor base roughness outside finish range')

    def block(kind,name,position):
        node=nodes.new(kind)
        node.name=_PREFIX+name
        node.label=name
        node.location=position
        return node

    coords=block('ShaderNodeTexCoord','Local object metres',(-1000,280))
    lattice=block('ShaderNodeVectorMath','Inverse groove spacing (1/m)',(-790,280))
    lattice.operation='MULTIPLY'
    lattice.inputs[1].default_value=_vector(recipe)
    links.new(coords.outputs['Object'],lattice.inputs[0])
    texture=block('ShaderNodeTexNoise','Longitudinal directional noise',(-570,280))
    texture.noise_dimensions='3D'
    texture.inputs['Scale'].default_value=1
    texture.inputs['Detail'].default_value=1
    texture.inputs['Roughness'].default_value=.35
    links.new(lattice.outputs['Vector'],texture.inputs['Vector'])
    remap=block('ShaderNodeMapRange','Restrained conductor roughness',(-310,290))
    remap.inputs['To Min'].default_value,remap.inputs['To Max'].default_value=_rough_bounds(rough)
    remap.clamp=True
    links.new(texture.outputs['Fac'],remap.inputs['Value'])
    links.new(remap.outputs['Result'],shader.inputs['Roughness'])
    bump=block('ShaderNodeBump','Micrometre tooling relief',(-300,-10))
    bump.inputs['Strength'].default_value=.24
    bump.inputs['Distance'].default_value=_BUMP_M
    links.new(texture.outputs['Fac'],bump.inputs['Height'])
    links.new(bump.outputs['Normal'],shader.inputs['Normal'])
    direction=block('ShaderNodeVectorTransform','Longitudinal tangent',(-770,-280))
    direction.vector_type='VECTOR'
    direction.convert_from='OBJECT'
    direction.convert_to='WORLD'
    direction.inputs[0].default_value=_axis(recipe)
    links.new(direction.outputs['Vector'],shader.inputs['Tangent'])
    # No longitudinal tangent on a perpendicular end cap. Taper anisotropy
    # there, while retaining the longitudinal material direction on side faces.
    geom=block('ShaderNodeNewGeometry','Surface basis',(-1000,-545))
    dot=block('ShaderNodeVectorMath','Parallel to face normal',(-555,-310))
    dot.operation='DOT_PRODUCT'
    links.new(geom.outputs['Normal'],dot.inputs[0])
    links.new(direction.outputs['Vector'],dot.inputs[1])
    absolute=block('ShaderNodeMath','Unsigned axial alignment',(-360,-365))
    absolute.operation='ABSOLUTE'
    links.new(dot.outputs['Value'],absolute.inputs[0])
    damp=block('ShaderNodeMapRange','Sidewall anisotropy',(-120,-340))
    damp.inputs['To Min'].default_value=_STRENGTH
    damp.inputs['To Max'].default_value=0
    damp.clamp=True
    links.new(absolute.outputs[0],damp.inputs['Value'])
    links.new(damp.outputs['Result'],shader.inputs['Anisotropic'])


def _json_value(value):
    if isinstance(value,(int,float,bool,str)) or value is None:
        return value
    try:
        return list(value)
    except TypeError:
        return getattr(value,'name',None)


def graph(material):
    """Stable readback of linked editable controls, excluding UI positions."""
    tree=material.node_tree
    return dict(
        nodes={n.name:dict(type=n.bl_idname,
            properties={k:_json_value(getattr(n,k)) for k in (
                'operation','vector_type','convert_from','convert_to','noise_dimensions','clamp','object')
                if hasattr(n,k)},
            inputs={s.identifier:_json_value(s.default_value) for s in n.inputs if hasattr(s,'default_value')})
               for n in sorted(tree.nodes,key=lambda x:x.name)},
        links=sorted([[l.from_node.name,l.from_socket.identifier,l.to_node.name,l.to_socket.identifier]
                      for l in tree.links]))


def inspect(scene, recipe):
    """Fresh file verification of shader structure, detached consumer and scale."""
    material=_target(scene,recipe)
    obj=scene.objects[recipe['asset_id']]
    _check(scene.unit_settings.scale_length==1 and list(obj.scale)==[1,1,1],
           'Metre brush needs applied scale, not normalized/generated coordinates')
    g=graph(material)
    nodes=g['nodes']
    def node(name,kind):
        n=nodes.get(_PREFIX+name)
        _check(n and n['type']==kind,'Missing brush node: '+name)
        return n
    def near(a,b):
        return math.isclose(a,b,rel_tol=1e-6,abs_tol=1e-10)
    def link(a,oa,b,ib):
        _check([a,oa,b,ib] in g['links'],'Missing brush link: '+a+' to '+b)
    node('Local object metres','ShaderNodeTexCoord')
    scale=node('Inverse groove spacing (1/m)','ShaderNodeVectorMath')
    _check(scale['properties']['operation']=='MULTIPLY'
           and all(near(a,b) for a,b in zip(scale['inputs']['Vector_001'],_vector(recipe))),
           'Brush inverse-metre scale did not reopen')
    texture=node('Longitudinal directional noise','ShaderNodeTexNoise')
    _check(texture['properties']['noise_dimensions']=='3D' and near(texture['inputs']['Scale'],1),
           'Brush texture policy changed')
    remap=node('Restrained conductor roughness','ShaderNodeMapRange')
    base=nodes['Principled BSDF']['inputs']['Roughness']
    _check(all(near(remap['inputs'][k],v) for k,v in zip(('To Min','To Max'),_rough_bounds(base))),
           'Brush roughness limits changed')
    bump=node('Micrometre tooling relief','ShaderNodeBump')
    _check(near(bump['inputs']['Distance'],_BUMP_M),'Brush relief changed')
    tan=node('Longitudinal tangent','ShaderNodeVectorTransform')
    _check(tan['inputs']['Vector']==_axis(recipe) and tan['properties']['convert_from']=='OBJECT'
           and tan['properties']['convert_to']=='WORLD','Brush tangent basis changed')
    link(_PREFIX+'Local object metres','Object',_PREFIX+'Inverse groove spacing (1/m)','Vector')
    link(_PREFIX+'Inverse groove spacing (1/m)','Vector',_PREFIX+'Longitudinal directional noise','Vector')
    link(_PREFIX+'Longitudinal directional noise','Fac',_PREFIX+'Restrained conductor roughness','Value')
    link(_PREFIX+'Longitudinal directional noise','Fac',_PREFIX+'Micrometre tooling relief','Height')
    link(_PREFIX+'Restrained conductor roughness','Result','Principled BSDF','Roughness')
    link(_PREFIX+'Micrometre tooling relief','Normal','Principled BSDF','Normal')
    link(_PREFIX+'Longitudinal tangent','Vector','Principled BSDF','Tangent')
    link(_PREFIX+'Sidewall anisotropy','Result','Principled BSDF','Anisotropic')
    return dict(**recipe, consumers=_consumer_ids(scene,material),
                characteristic_spacing_m=recipe['spacing_m'],
                texture_basis='applied local object metres', along_across_scale_ratio=_ASPECT,
                inverse_m=_vector(recipe), roughness_range=list(_rough_bounds(base)),
                relief_m=_BUMP_M, max_sidewall_anisotropy=_STRENGTH, verified=True)
