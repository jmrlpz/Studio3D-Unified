"""Local Blender-only adapter. Returns a NEW material; never mutates a mesh or replaces a slot."""
from pathlib import Path
import json
import math
import bpy

def build_plate_material(folder, *, name='Observed stone', roughness_prior=.78, fallback_linear=(.18,.17,.15),
                         uv_metres=False, strength=1., metric_size=None):
    """Use ordinary normalized UVs, or named metre-valued active UVs (set uv_metres=True).
    Unobserved area retains a shader prior. Evidence describes color/normal, never roughness."""
    folder=Path(folder).resolve()
    rep=json.loads((folder/'material.json').read_text(encoding='utf-8'))
    if rep.get('schema')!='studio3d.diffuse-plate.v1' or not 0<=roughness_prior<=1 or not 0<=strength<=1:
        raise ValueError('Expected calibrated plate plus bounded roughness prior and normal strength')
    if len(fallback_linear)!=3 or not all(math.isfinite(v) and 0<=v<=1 for v in fallback_linear):
        raise ValueError('Invalid fallback color')
    size=metric_size or rep['size_metres']
    if len(size)!=2 or not all(math.isfinite(v) and v>0 for v in size):
        raise ValueError('Expected finite positive capture dimensions')
    maps={}
    for key in ('diffuse','tangent_normal_gl','supported'):
        path=(folder/rep['maps'][key]).resolve()
        if not path.is_relative_to(folder) or not path.is_file():raise ValueError('Missing local '+key)
        maps[key]=path
    m=bpy.data.materials.new(name);m.use_nodes=True;nt=m.node_tree;bs=nt.nodes.get('Principled BSDF');bs.inputs['Roughness'].default_value=roughness_prior
    bs.label='Dielectric/roughness are author priors';m['studio3d.material_source']=rep['schema'];m['studio3d.supported_fraction']=rep['coverage']
    m['studio3d.uv_size_m']=list(size);m['studio3d.roughness_source']='explicit author prior'
    uv=nt.nodes.new('ShaderNodeTexCoord');uv.location=(-1000,150)
    coord=uv.outputs['UV']
    if uv_metres:
        scale=nt.nodes.new('ShaderNodeVectorMath');scale.operation='MULTIPLY';scale.label='Metres to captured patch UV'
        scale.inputs[1].default_value=(1/size[0],1/size[1],1);scale.location=(-800,150)
        nt.links.new(coord,scale.inputs[0]);coord=scale.outputs[0]
    textures={}
    for j,(key,path) in enumerate(maps.items()):
        tex=nt.nodes.new('ShaderNodeTexImage');tex.location=(-540,380-245*j)
        tex.image=bpy.data.images.load(str(path),check_existing=True)
        tex.image.colorspace_settings.name='sRGB' if key=='diffuse' else 'Non-Color'
        tex.extension='REPEAT';tex.label=key;tex.image.pack();nt.links.new(coord,tex.inputs[0]);textures[key]=tex
    # Interpolate premultiplied maps without tinting a valid border black.
    eps=nt.nodes.new('ShaderNodeMath');eps.operation='MAXIMUM';eps.inputs[1].default_value=.001;eps.location=(-310,-180)
    nt.links.new(textures['supported'].outputs[0],eps.inputs[0])
    inv=nt.nodes.new('ShaderNodeMath');inv.operation='DIVIDE';inv.inputs[0].default_value=1;inv.location=(-130,-180);nt.links.new(eps.outputs[0],inv.inputs[1])
    fix=nt.nodes.new('ShaderNodeVectorMath');fix.operation='SCALE';fix.location=(-100,360)
    nt.links.new(textures['diffuse'].outputs[0],fix.inputs[0]);nt.links.new(inv.outputs[0],fix.inputs['Scale'])
    mix=nt.nodes.new('ShaderNodeMixRGB');mix.label='Measured only where supported';mix.location=(130,260)
    mix.inputs[1].default_value=(*fallback_linear,1);nt.links.new(textures['supported'].outputs[0],mix.inputs[0]);nt.links.new(fix.outputs[0],mix.inputs[2])
    normal=nt.nodes.new('ShaderNodeNormalMap');normal.space='TANGENT';normal.location=(100,-80);normal.inputs['Strength'].default_value=strength
    nt.links.new(textures['tangent_normal_gl'].outputs[0],normal.inputs['Color']);nt.links.new(normal.outputs[0],bs.inputs['Normal'])
    bs.location=(395,170);nt.nodes.get('Material Output').location=(690,170);nt.links.new(mix.outputs[0],bs.inputs['Base Color'])
    return m
