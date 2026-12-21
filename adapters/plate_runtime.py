"""Optional Blender-native and glTF-ready bindings for calibrated diffuse plates.

Object projection assumes applied transforms (one local Blender unit = one metre).
Use on intentionally selected, authorized meshes. Returns new datablocks; no installer/network.
"""
from pathlib import Path
import json
import math
import bpy

def _maps(folder,fallback_linear):
    folder=Path(folder).resolve()
    rep=json.loads((folder/'material.json').read_text(encoding='utf-8'))
    if rep.get('schema')!='studio3d.diffuse-plate.v1':raise ValueError('Not a recovered diffuse plate')
    wh=rep.get('size_metres')
    if not isinstance(wh,list) or len(wh)!=2 or not all(isinstance(x,(int,float)) and math.isfinite(x) and x>0 for x in wh):
        raise ValueError('Invalid measured patch dimensions')
    if len(fallback_linear)!=3 or not all(math.isfinite(v) and 0<=v<=1 for v in fallback_linear):
        raise ValueError('Invalid fallback reflectance')
    files={}
    for key in ('diffuse','tangent_normal_gl','supported'):
        p=(folder/rep['maps'][key]).resolve()
        if not p.is_relative_to(folder) or not p.is_file():raise ValueError('Missing local '+key)
        files[key]=p
    return wh,files

def map_runtime_uv(mesh, size_metres, *, uv_name='S3D_Plate_Metric'):
    """Write split cubic UVs on caller's derivative mesh using local face normal.
    Returns new UV layer; no vertex/face edits. A newly created UV layer becomes active."""
    if uv_name in mesh.uv_layers: raise ValueError('UV layer exists; provide a fresh derivative')
    if len(size_metres)!=2 or not all(math.isfinite(v) and v>0 for v in size_metres): raise ValueError('Invalid physical size')
    u=mesh.uv_layers.new(name=uv_name,do_init=False)
    for f in mesh.polygons:
        axis=max(range(3),key=lambda i:abs(f.normal[i])); sg=1 if f.normal[axis]>=0 else -1
        for loop in f.loop_indices:
            x,y,z=mesh.vertices[mesh.loops[loop].vertex_index].co
            if axis==0: a,b=sg*y,z
            elif axis==1: a,b=-sg*x,z
            else:a,b=sg*x,y
            u.data[loop].uv=(a/size_metres[0],b/size_metres[1])
    mesh.uv_layers.active=u;u.active_render=True
    return u

def make_runtime_plate_derivative(mesh, size_metres, *, uv_name='S3D_Plate_Metric'):
    '''Copy and triangulate a source mesh for guaranteed explicit glTF tangents; never edit the master.'''
    import bmesh
    result=mesh.copy(); bm=bmesh.new()
    try:
        bm.from_mesh(result);bmesh.ops.triangulate(bm,faces=list(bm.faces));bm.to_mesh(result)
    finally:bm.free()
    result.update();map_runtime_uv(result,size_metres,uv_name=uv_name);result.calc_tangents(uvmap=uv_name)
    return result

def _baked_color(files, dest, fallback):
    dest=Path(dest).resolve()
    if dest.exists():raise ValueError('Refuse to overwrite baked map')
    dest.parent.mkdir(exist_ok=True,parents=True)
    import numpy as np
    # Byte-backed image.pixels may expose file-code values. Read Non-Color then decode explicitly.
    color=bpy.data.images.load(str(files['diffuse']),check_existing=False);color.colorspace_settings.name='Non-Color'
    mask=bpy.data.images.load(str(files['supported']),check_existing=False);mask.colorspace_settings.name='Non-Color'
    try:
        W,H=color.size[:]
        if mask.size[:]!=color.size[:]:raise ValueError('Mask dimension mismatch')
        arr=np.empty(W*H*4,np.float32);color.pixels.foreach_get(arr)
        coverage=np.empty_like(arr);mask.pixels.foreach_get(coverage)
        arr=arr.reshape(-1,4);w=(coverage.reshape(-1,4)[:,0:1]>.5)
        encoded=arr[:,:3].copy(); linear=np.where(encoded<=.04045,encoded/12.92,((encoded+.055)/1.055)**2.4)
        arr[:,:3]=np.where(w,linear,fallback)
        arr[:,3]=1
        # Generated float images hold scene linear data. Save to sRGB PNG via a scene
        # with a known Standard transform and neutral exposure, isolated from the live scene.
        generated=bpy.data.images.new('S3D temporary bake',width=W,height=H,alpha=False,float_buffer=True)
        sc=bpy.data.scenes.new('S3D calibrated bake scratch')
        try:
            generated.pixels.foreach_set(arr.ravel());generated.update()
            sc.view_settings.view_transform='Standard';sc.view_settings.look='None'
            sc.view_settings.exposure=0;sc.view_settings.gamma=1
            sc.render.image_settings.file_format='PNG';sc.render.image_settings.color_mode='RGB';sc.render.image_settings.color_depth='8';sc.render.dither_intensity=0
            generated.save_render(str(dest),scene=sc)
        finally:bpy.data.scenes.remove(sc);bpy.data.images.remove(generated)
    finally:bpy.data.images.remove(color);bpy.data.images.remove(mask)
    return dest

def build_projection_material(folder, baked_color, *, mode='native-box-color', name='Observed dry stone',
                              roughness_prior=.78, fallback_linear=(.18,.17,.15), blend=.24, uv_name='S3D_Plate_Metric'):
    """native-box-color: native blended BOX projection; intentionally no tangent normals.
    runtime-uv: single direct base/normal texture pair and active metric UVs; GLB suitable.
    Writes ONLY a new baked color PNG, returns a new packed material; caller assigns it."""
    if mode not in ('native-box-color','runtime-uv'):raise ValueError('Unsupported binding')
    if not (math.isfinite(roughness_prior) and 0<=roughness_prior<=1 and math.isfinite(blend) and 0<=blend<=1):
        raise ValueError('Invalid settings')
    wh,files=_maps(folder,fallback_linear)
    if mode=='native-box-color' and abs(wh[0]-wh[1])>.0001*max(wh):raise ValueError('Box projection requires a square physical plate')
    bc=_baked_color(files,baked_color,fallback_linear)
    m=bpy.data.materials.new(name);m.use_nodes=True;nt=m.node_tree;bs=nt.nodes['Principled BSDF']
    bs.inputs['Roughness'].default_value=roughness_prior
    bs.label='Dielectric and roughness are author priors';m['s3d.mapping']=mode;m['s3d.patch_m']=list(wh)
    m['s3d.fallback_linear']=list(fallback_linear);m['s3d.normal_use']='none: no consistent single tangent frame' if mode=='native-box-color' else 'OpenGL +Y on oriented cubic UV; seams possible'
    app=nt.nodes.new('ShaderNodeTexImage');app.label='Recovered color; unknowns use author fallback';app.image=bpy.data.images.load(str(bc),check_existing=False);app.image.colorspace_settings.name='sRGB';app.image.pack()
    nt.links.new(app.outputs[0],bs.inputs['Base Color'])
    if mode=='native-box-color':
        coord=nt.nodes.new('ShaderNodeTexCoord');scale=nt.nodes.new('ShaderNodeVectorMath');scale.operation='SCALE';scale.inputs['Scale'].default_value=1/wh[0];scale.label='Metres to captured patch';
        nt.links.new(coord.outputs['Object'],scale.inputs[0]);nt.links.new(scale.outputs[0],app.inputs[0]);app.projection='BOX';app.projection_blend=blend
        coord.location=(-830,190);scale.location=(-620,190)
    else:
        coord=nt.nodes.new('ShaderNodeUVMap');coord.uv_map=uv_name;nt.links.new(coord.outputs['UV'],app.inputs[0]);coord.location=(-830,190)
        tex=nt.nodes.new('ShaderNodeTexImage');tex.image=bpy.data.images.load(str(files['tangent_normal_gl']),check_existing=False);tex.image.colorspace_settings.name='Non-Color';tex.image.pack()
        norm=nt.nodes.new('ShaderNodeNormalMap');norm.uv_map=uv_name;norm.space='TANGENT';nt.links.new(coord.outputs['UV'],tex.inputs[0]);nt.links.new(tex.outputs[0],norm.inputs['Color']);nt.links.new(norm.outputs[0],bs.inputs['Normal'])
        tex.location=(-430,-160);norm.location=(-110,-160)
    app.location=(-430,190);bs.location=(120,200);nt.nodes['Material Output'].location=(400,200)
    return m

