"""Render a named camera and one-light-at-a-time basis or explicit gains in a trusted scene."""
import json
import sys
from pathlib import Path
import bpy
sys.path.insert(0, str(Path(__file__).parent))
from native import open_scene, configure, render, save_copy


def main(out,job):
    scene=open_scene(job['source'])
    lights=[scene.objects[name] for name in job['lights']]
    if any(o.type!='LIGHT' or o.data.users>1 or o.library or o.data.library or
           o.data.animation_data or o.data.energy<=0 for o in lights):
        raise ValueError('Use independent positive local static light data')
    energies=[o.data.energy for o in lights]
    def set_gains(gains):
        for l,w,g in zip(lights,energies,gains,strict=True):
            l.data.energy=w*g
        bpy.context.view_layer.update()
    if job.get('save'):
        set_gains(job['gains'])
        save_copy(out/'candidate.blend')
    configure(scene,job['width'],job['samples'])
    records={}
    for i,cam in enumerate(job['cameras']):
        if job.get('basis') and i==0:
            for j in range(-1,len(lights)):
                set_gains([float(k==j) for k in range(len(lights))])
                key='dark' if j<0 else f'light-{j}'
                records[key]=render(scene,cam,out/(key+'.png'))
        set_gains(job['gains'])
        key=f'view-{i}'
        records[key]=render(scene,cam,out/(key+'.png'))
        if i==0 and job.get('repeat'):
            records['repeat']=render(scene,cam,out/'repeat.png')
    return dict(captures=records, watts=energies, look=scene.view_settings.look,
                transform=scene.view_settings.view_transform)


out=Path(sys.argv[-1])
(out/'plates.json').write_text(json.dumps(main(out,json.loads((out/'job.json').read_text())),indent=2))
