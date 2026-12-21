"""Matched native vs FFmpeg and Unified packed-map repair; all input textures generated locally."""
import hashlib
import json
import math
import shutil
import struct
import subprocess
import sys
import time
import zlib
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from studio3d.tech_materials import orm_roughness


def pack_map(path,w,h,seed):
    y,x=np.mgrid[:h,:w]
    a=.5+.17*np.sin(.25*x+.09*y)+.18*np.cos(.49*y-.08*x)
    b=.5+.23*np.sin(.32*x+.61*y)+.14*np.cos(.8*x-.181*y)
    rgb=np.round(np.stack([.30+.67*a,.23+.49*b,.03+.13*(1-a)],axis=2)*255).astype(np.uint8)
    rgb=np.roll(rgb,seed,axis=0)
    def chunk(k,data):
        return struct.pack('>I',len(data))+k+data+struct.pack('>I',zlib.crc32(k+data))
    path.write_bytes(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',w,h,8,2,0,0,0))+
                     chunk(b'IDAT',zlib.compress(b''.join(b'\0'+row.tobytes() for row in rgb)))+chunk(b'IEND',b''))
    return rgb[:,:,1]


def rig(transfer):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    scene.render.engine='CYCLES'; scene.cycles.device='CPU'
    scene.cycles.samples=12; scene.cycles.seed=22; scene.cycles.use_adaptive_sampling=False
    scene.cycles.use_denoising=False
    scene.render.threads_mode='FIXED'; scene.render.threads=2
    scene.render.resolution_x=96; scene.render.resolution_y=60; scene.render.resolution_percentage=100
    scene.render.image_settings.file_format='OPEN_EXR'
    scene.render.image_settings.color_depth='32'; scene.render.image_settings.color_mode='RGB'
    scene.world=bpy.data.worlds.new('Neutral low ambient')
    scene.world.use_nodes=True
    scene.world.node_tree.nodes.get('Background').inputs['Strength'].default_value=.13
    if transfer:
        bpy.ops.mesh.primitive_cube_add(size=2.)
        form=bpy.context.object
        form.scale=(.92,.61,.18)
        bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
        bevel=form.modifiers.new('Editable tile edge','BEVEL')
        bevel.width=.10; bevel.segments=5
    else:
        bpy.ops.mesh.primitive_uv_sphere_add(segments=80,ring_count=40)
        form=bpy.context.object
        form.scale=(1,.65,.37)
        for p in form.data.polygons: p.use_smooth=True
    form.name='Cast composite coupon'
    bpy.ops.object.camera_add()
    cam=bpy.context.object; cam.data.type='ORTHO'; cam.data.ortho_scale=2.5
    scene.camera=cam
    bpy.ops.object.light_add(type='AREA')
    lamp=bpy.context.object; lamp.data.size=.9; lamp.data.energy=100
    return scene,form,cam,lamp


def look_at(obj, xyz):
    obj.location=xyz
    obj.rotation_euler=(-Vector(xyz)).to_track_quat('-Z','Y').to_euler()


def material(path,gray=None,mode='correct',transfer=False):
    m=bpy.data.materials.new(mode); m.use_nodes=True
    t=m.node_tree; n=t.nodes; link=t.links.new
    p=n['Principled BSDF']; p.distribution='GGX'
    p.inputs['IOR'].default_value=1.58 if transfer else 1.49
    p.inputs['Coat Weight'].default_value=.11
    p.inputs['Coat Roughness'].default_value=.42
    uv=n.new('ShaderNodeTexCoord')
    def texture(src,space,name):
        tex=n.new('ShaderNodeTexImage')
        tex.name=name
        tex.image=bpy.data.images.load(str(src),check_existing=False)
        tex.image.colorspace_settings.name=space
        tex.image.pack()
        link(uv.outputs['UV'],tex.inputs['Vector'])
        return tex
    display=texture(path,'sRGB','Shared original sRGB consumer')
    blend=n.new('ShaderNodeMixRGB')
    blend.inputs[0].default_value=.14
    blend.inputs[1].default_value=(.14,.087,.06,1) if transfer else (.20,.18,.147,1)
    link(display.outputs['Color'],blend.inputs[2]); link(blend.outputs[0],p.inputs['Base Color'])
    noise=n.new('ShaderNodeTexNoise'); noise.inputs['Scale'].default_value=29
    link(uv.outputs['Object'],noise.inputs['Vector'])
    bump=n.new('ShaderNodeBump'); bump.inputs['Distance'].default_value=.01; bump.inputs['Strength'].default_value=.3
    link(noise.outputs['Fac'],bump.inputs['Height']); link(bump.outputs[0],p.inputs['Normal'])
    if gray is not None:
        link(texture(gray,'Non-Color','External unpacked green').outputs['Color'],p.inputs['Roughness'])
        return m
    if mode=='unsupported':
        link(noise.outputs['Fac'],p.inputs['Roughness'])
        return m
    rgb=n.new('ShaderNodeSeparateColor')
    tex=texture(path,'Non-Color','Explicit data map') if mode=='correct' else display
    link(tex.outputs['Color'],rgb.inputs['Color'])
    link(rgb.outputs['Green' if mode=='correct' else 'Blue'],p.inputs['Roughness'])
    return m


def read_pixels(path):
    im=bpy.data.images.load(str(path),check_existing=False)
    arr=np.empty(len(im.pixels),dtype=np.float32); im.pixels.foreach_get(arr)
    w,h=im.size
    bpy.data.images.remove(im)
    return arr.reshape(h,w,4)


def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()


def run(folder, dims, seed, cameras):
    folder.mkdir()
    path,gray=folder/'orm.png',folder/'external-roughness.png'
    expected=pack_map(path,*dims,seed)
    app=shutil.which('ffmpeg')
    if not app: raise RuntimeError('FFmpeg is required for optional external arm')
    started=time.perf_counter()
    args=[app,'-hide_banner','-v','warning','-y','-threads','1','-filter_threads','1',
          '-i',str(path),'-vf','format=gbrp,extractplanes=g','-frames:v','1','-pix_fmt','gray',
          '-threads','1',str(gray)]
    proc=subprocess.run(args,check=True,capture_output=True,text=True,timeout=15)
    capture_seconds=time.perf_counter()-started
    (folder/'ffmpeg.log').write_text(proc.stderr,encoding='utf-8')
    transfer=seed != 0
    r=rig(transfer); s,form,cam,lamp=r
    material_set={}
    start=time.perf_counter(); material_set['A-native']=material(path,transfer=transfer)
    a_seconds=time.perf_counter()-start
    material_set['A-fault']=material(path,mode='fault',transfer=transfer)
    control=material_set['A-fault']
    form.data.materials.append(control)
    baseline=folder/'fault-source.blend'
    bpy.ops.wm.save_as_mainfile(filepath=str(baseline)); original=sha(baseline)
    start=time.perf_counter(); material_set['D-ffmpeg']=material(path,gray,transfer=transfer)
    d_seconds=time.perf_counter()-start
    proposal=control.copy(); proposal.name='Unified selected staged copy'
    start=time.perf_counter(); review=orm_roughness(proposal,apply=True)
    e_seconds=time.perf_counter()-start
    material_set['E-unified']=proposal
    for k in ['A-native','E-unified']:
        assert orm_roughness(material_set[k],apply=True)['status']=='healthy'
    assert review['status']=='staged' and len(review['reasons'])==2
    source_color=proposal.node_tree.nodes['Shared original sRGB consumer']
    assert source_color.image.colorspace_settings.name=='sRGB' and source_color.outputs['Color'].is_linked
    assert orm_roughness(control)['status']=='repairable'
    untouched=material(path,mode='unsupported',transfer=transfer)
    snapshot=len(untouched.node_tree.nodes)
    try: orm_roughness(untouched,apply=True)
    except ValueError as ex: rejected=str(ex)
    else: raise AssertionError('Expected non-ORM graph rejection')
    assert len(untouched.node_tree.nodes)==snapshot
    external=material_set['D-ffmpeg'].node_tree.nodes['External unpacked green'].image
    pixels=np.array(external.pixels[:],dtype=float).reshape(dims[1],dims[0],4)
    max_byte_error=int(np.abs(np.rint(pixels[::-1,:,0]*255)-expected).max())
    assert max_byte_error == 0
    reports={}
    for arm,mat in material_set.items():
        form.data.materials[0]=mat
        state=[]
        for idx,(cam_pos,light_pos,color) in enumerate(cameras):
            look_at(cam,cam_pos);look_at(lamp,light_pos);lamp.data.color=color
            s.render.filepath=str(folder/f'{arm}-view{idx}.exr')
            clock=time.perf_counter(); bpy.ops.render.render(write_still=True)
            dt=time.perf_counter()-clock
            img=read_pixels(Path(s.render.filepath))
            state.append((img,dt))
        s.render.filepath='//preview.exr'
        dst=folder/(arm+'.blend')
        bpy.ops.wm.save_as_mainfile(filepath=str(dst))
        reports[arm]={'renders':[dict(seconds=d) for _,d in state],'blend_bytes':dst.stat().st_size,'blend_sha256':sha(dst)}
        if arm=='A-native':
            reference=[x.copy() for x,_ in state]
        for i,(x,_) in enumerate(state):
            # Fixed interior pixels away from silhouette. No post effects, no display curves.
            target=reference[i][23:37,27:69,:3]
            observed=x[23:37,27:69,:3]
            reports[arm]['renders'][i]['fixed_interior_linear_mae']=float(np.abs(target-observed).mean())
    assert sha(baseline)==original
    for arm in ['D-ffmpeg','E-unified']:
        assert all(x['fixed_interior_linear_mae']<=.001 for x in reports[arm]['renders'])
    assert min(x['fixed_interior_linear_mae'] for x in reports['A-fault']['renders'])>.001
    bpy.ops.wm.open_mainfile(filepath=str(folder/'E-unified.blend'),use_scripts=False)
    resumed=bpy.data.objects['Cast composite coupon'].data.materials[0]
    assert orm_roughness(resumed)['status']=='healthy'
    reopened_image=resumed.node_tree.nodes['Shared original sRGB consumer'].image
    assert reopened_image.colorspace_settings.name=='sRGB' and reopened_image.packed_file
    return dict(arms=reports, sources_sha256=[sha(path),sha(gray)], original_unchanged_sha256=original,
                ffmpeg_max_byte_error=max_byte_error, fftool_command=args[1:], unsupported_rejection=rejected,
                scene_commit_review=review, seconds=dict(native_author=a_seconds, external_decode=capture_seconds,
                external_author=d_seconds, unified_preflight_and_repair=e_seconds))


def main():
    out=Path(sys.argv[sys.argv.index('--')+1]).resolve()
    out.mkdir(parents=True,exist_ok=False)
    a=[((0,-2.7,2.2),(-.35,-2.1,2.3),(1,.87,.66)), ((.4,-1.7,2.95),(.28,-2.3,2.8),(.64,.82,1))]
    b=[((-.42,-1.8,2.9),(-.4,-2,2.81),(.76,1,.79))]
    results=dict(blender=bpy.app.version_string, primary=run(out/'primary',(64,64),0,a),
                 transfer=run(out/'transfer',(47,35),9,b))
    (out/'report.json').write_text(json.dumps(results,indent=2,allow_nan=False)+'\n',encoding='utf-8')
    print('ORM comparisons passed: native, FFmpeg, explicit staged repair, fault, rejection and transfer.')


if __name__=='__main__':main()
