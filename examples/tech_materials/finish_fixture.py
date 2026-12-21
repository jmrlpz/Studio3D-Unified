"""New curved ceramic finish evidence; never opens a historical file."""
import hashlib
import json
import math
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from studio3d.tech_materials import choose_finish, stage_masked_roughness, validate_finish

W,H = 64,40
TRAIN = [('side-red', 11, ( .29,-.40,1), (1,.63,.38)),
         ('rise-white', 30, (-.22,-.14,1), (.88,1,.89))]
HELD = [('dip-blue', -20, (.14,.31,1), (.57,.78,1)),
        ('low-amber', 41, (-.26,-.56,1), (1,.76,.47))]
ROI = [(x,y) for y in range(17,23,2) for x in range(15,26,2)] + [
       (x,y) for y in range(17,23,2) for x in range(39,50,2)]


def write(path,data):
    path.write_text(json.dumps(data,indent=2,allow_nan=False)+'\n',encoding='utf-8')


def init():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s=bpy.context.scene
    s.render.engine='CYCLES'
    s.cycles.device='CPU'
    s.cycles.samples=12
    s.cycles.seed=2
    s.cycles.max_bounces=1
    s.cycles.use_denoising=False
    s.cycles.use_adaptive_sampling=False
    s.render.threads_mode='FIXED'
    s.render.threads=2
    s.render.resolution_x,s.render.resolution_y,s.render.resolution_percentage=W,H,100
    s.render.image_settings.file_format='OPEN_EXR'
    s.render.image_settings.color_mode='RGB'
    s.render.image_settings.color_depth='32'
    s.world=bpy.data.worlds.new('Black studio')
    s.world.use_nodes=True
    s.world.node_tree.nodes.get('Background').inputs['Strength'].default_value=0
    verts=[]
    for y in [-.86,.86]:
        for i in range(65):
            x=(i-32)/32
            verts.append((x,y,.24*(1-x*x)))
    quads=[(i,i+1,i+66,i+65) for i in range(64)]
    mesh=bpy.data.meshes.new('Curved ceramic sample')
    mesh.from_pydata(verts,[],quads)
    item=bpy.data.objects.new('Pressed curved ceramic',mesh)
    s.collection.objects.link(item)
    for p in mesh.polygons:
        p.use_smooth=True
    bpy.ops.object.camera_add()
    cam=bpy.context.object
    cam.data.type='ORTHO'
    cam.data.ortho_scale=2.38
    s.camera=cam
    bpy.ops.object.light_add(type='SUN')
    lamp=bpy.context.object
    lamp.data.energy=1.8
    lamp.data.angle=.014
    return s,item,cam,lamp


def material(name,target=False):
    mat=bpy.data.materials.new(name)
    mat.use_nodes=True
    tree=mat.node_tree
    n=tree.nodes
    p=n.get('Principled BSDF')
    p.distribution='GGX'
    p.inputs['Base Color'].default_value=(.047,.154,.205,1)
    p.inputs['IOR'].default_value=1.51
    p.inputs['Coat Weight'].default_value=.16
    p.inputs['Coat Roughness'].default_value=.31
    t=n.new('ShaderNodeTexCoord')
    noise=n.new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value=13.7
    tree.links.new(t.outputs['Object'],noise.inputs['Vector'])
    def map_value(lo,hi):
        node=n.new('ShaderNodeMapRange')
        node.inputs['To Min'].default_value=lo
        node.inputs['To Max'].default_value=hi
        tree.links.new(noise.outputs['Fac'],node.inputs['Value'])
        return node.outputs['Result']
    rough=map_value(.20,.37)
    sep=n.new('ShaderNodeSeparateXYZ')
    tree.links.new(t.outputs['Generated'],sep.inputs[0])
    cmp=n.new('ShaderNodeMath')
    cmp.name='Painted finish region 0.5'
    cmp.operation='LESS_THAN'
    cmp.inputs[1].default_value=.5
    tree.links.new(sep.outputs['X'],cmp.inputs[0])
    bump=n.new('ShaderNodeBump')
    bump.inputs['Distance'].default_value=.0025
    bump.inputs['Strength'].default_value=.31
    tree.links.new(noise.outputs['Fac'],bump.inputs['Height'])
    tree.links.new(bump.outputs[0],p.inputs['Normal'])
    tree.links.new(bump.outputs[0],p.inputs['Coat Normal'])
    if target:
        # Author the target with different map endpoints, selected by a scalar mix.
        # This does not call the correction helper and the +.133 target is off-grid.
        mix=n.new('ShaderNodeMix')
        mix.data_type='FLOAT'
        for out,i in [(cmp.outputs[0],0),(rough,2),(map_value(.333,.503),3)]:
            tree.links.new(out,mix.inputs[i])
        rough=mix.outputs[0]
    tree.links.new(rough,p.inputs['Roughness'])
    return mat


def capture(rig,mat,spec,folder,arm):
    s,item,cam,lamp=rig
    if item.data.materials:
        item.data.materials[0]=mat
    else:
        item.data.materials.append(mat)
    name,angle,light,color=spec
    rad=math.radians(angle)
    aim=Vector((0,0,.11))
    view=Vector((0,math.sin(rad),math.cos(rad)))
    right=Vector((1,0,0))
    cam.matrix_world=Matrix((right,view.cross(right),view)).transposed().to_4x4()
    cam.location=aim+5*view
    lamp.rotation_euler=(-Vector(light)).to_track_quat('-Z','Y').to_euler()
    lamp.data.color=color
    path=folder/f'{name}-{arm}.exr'
    s.render.filepath=str(path)
    bpy.ops.render.render(write_still=True)
    im=bpy.data.images.load(str(path),check_existing=False)
    arr=np.empty(len(im.pixels),dtype=np.float32)
    im.pixels.foreach_get(arr)
    arr=arr.reshape(H,W,4)
    # Camera rotates around local X only; projecting these X bins cannot cross X=0 mask boundary.
    rgb=[arr[y,x,:3].tolist() for x,y in ROI]
    if min(max(p) for p in rgb) <= .001:
        raise ValueError(f'{path.name}: ROI left the lit sample')
    bpy.data.images.remove(im)
    return rgb


def main():
    out=Path(sys.argv[sys.argv.index('--')+1]).resolve()
    out.mkdir(parents=True,exist_ok=False)
    rig=init()
    base=material('Original linked satin ceramic')
    target=material('Target authored wider lobe',target=True)
    rig[1].data.materials.append(base)
    bpy.ops.wm.save_as_mainfile(filepath=str(out/'original.blend'))
    digest=lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
    before=digest(out/'original.blend')
    def new_trial(delta,wrong_mask=False):
        mat=base.copy()
        mat.name='Trial '+str(delta)+(' leaking' if wrong_mask else '')
        mask=mat.node_tree.nodes.get('Painted finish region 0.5')
        if wrong_mask:
            mask.inputs[1].default_value=.96
        change=stage_masked_roughness(mat,mask.outputs[0],delta)
        return mat,change
    trials={d:new_trial(d)[0] for d in (-.10,.07,.14,.20)}
    def finish_inputs(mat):
        n=mat.node_tree.nodes['Principled BSDF']
        return dict(coat=n.inputs['Coat Weight'].default_value,
                    base=list(n.inputs['Base Color'].default_value),
                    links={k:n.inputs[k].links[0].from_node.name for k in ('Normal','Coat Normal')})
    protected_graph=finish_inputs(base)
    for d,mat in trials.items():
        assert finish_inputs(mat) == protected_graph
    def inputs(spec):
        k=spec[0]
        return dict(id=k,illumination=k,edit=list(range(len(ROI)//2)),
                    protect=list(range(len(ROI)//2,len(ROI))),
                    initial=capture(rig,base,spec,out,'initial'), target=capture(rig,target,spec,out,'target'))
    training=[]
    for spec in TRAIN:
        frame=inputs(spec)
        frame['candidates']={str(d):capture(rig,mat,spec,out,'trial'+str(d)) for d,mat in trials.items()}
        training.append(frame)
    report=choose_finish(training,{'absolute':.003,'relative':.021})
    write(out/'train-input.json',training)
    write(out/'train-report.json',report)
    delta=report['candidate_delta']
    if delta is None:
        raise ValueError('Training failed to advance a bounded candidate')
    chosen,change=new_trial(delta)
    bad,_=new_trial(delta,wrong_mask=True)
    controls=[inputs(spec) for spec in HELD]
    good=[dict(frame,delta=delta,candidate=capture(rig,chosen,spec,out,'selected'))
          for frame,spec in zip(controls,HELD,strict=True)]
    leaky=[dict(frame,delta=delta,candidate=capture(rig,bad,spec,out,'leaky-mask'))
           for frame,spec in zip(controls,HELD,strict=True)]
    a,b=validate_finish(report,good),validate_finish(report,leaky)
    write(out/'held-input.json',{'selected':good,'leaky':leaky})
    write(out/'control-report.json',dict(accepted=a,rejected=b,stage=change,samples=len(ROI),
        author_target_delta=.133,blender=bpy.app.version_string,original_sha256=before))
    if a['status']!='accepted' or b['status']!='held' or not any('protected drift' in r for r in b['reasons']):
        raise ValueError('Native accept/reject gates did not behave as expected')
    rig[1].data.materials[0]=chosen
    rig[0].render.filepath='//inspection.exr'
    bpy.ops.wm.save_as_mainfile(filepath=str(out/'selected.blend'))
    assert digest(out/'original.blend') == before
    bpy.ops.wm.open_mainfile(filepath=str(out/'selected.blend'),use_scripts=False)
    installed=bpy.data.objects['Pressed curved ceramic'].data.materials[0]
    assert finish_inputs(installed)==protected_graph
    wrapped=installed.node_tree.nodes['Principled BSDF'].inputs['Roughness'].links[0].from_node
    assert wrapped.get('studio3d_finish_v1')
    assert wrapped.inputs[2].links[0].from_node.name==change['original_node']
    print('Accepted bounded native finish; vetoed native mask spill and reopened selected graph.')


if __name__=='__main__':
    main()
