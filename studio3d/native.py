"""Run reviewed native Blender work in fresh derivative folders."""
from pathlib import Path
import shutil
from .base import ROOT, blender, digest, hashes, invoke, read, require, root_dir, write, Exhausted


def quality(width, samples):
    require(128 <= width <= 4096 and 1 <= samples <= 1024, 'Width 128–4096, samples 1–1024')
    return dict(width=width, samples=samples)


def build(out, job, script='native', timeout=600):
    out = root_dir(out)
    out.mkdir(parents=True, exist_ok=False)
    if shutil.disk_usage(out).free < 1024**3:
        raise Exhausted('Keep 1 GiB free')
    write(out/'job.json', job)
    log = invoke([blender(), '-b', '--factory-startup', '--disable-autoexec', '--python-exit-code',
                  '1', '--python', ROOT/'adapters'/(script+'.py'), '--', out], timeout)
    (out/'render.log').write_text(log, encoding='utf8')
    return out


def audit(a):
    source = root_dir(a.blend)
    require(source.is_file() and source.suffix.lower()=='.blend', 'Choose an existing Blender scene')
    require(not a.fix or a.objects, 'Name the meshes to change')
    require(a.fix!='seat' or a.support, 'Provide a surface for contact')
    require(not a.support or a.objects, 'Name the contact subjects')
    require(len(a.cameras)<=8 and len(set(a.objects))==len(a.objects), 'Too many cameras or duplicate meshes')
    original = digest(source)
    out = build(a.out, dict(source=str(source), sha256=original, cameras=a.cameras, fix=a.fix,
                support=a.support, objects=a.objects, **quality(a.width,a.samples)))
    require(original==digest(source), 'Input changed during inspection')
    r = read(out/'audit.json')
    invalid = {k:v['incoherent'] for k,v in r['meshes'].items() if v['incoherent']}
    notes = []
    for name, mat in r['materials'].items():
        if any(m['suspect_data'] for m in mat.get('maps', [])):
            notes.append([name, 'Check gamma on scalar map'])
        if mat.get('Transmission Weight') not in (None,0,'linked') and mat.get('Metallic') not in (None,0,'linked'):
            notes.append([name, 'Mixed metal and transmission. Verify intent'])
    result = dict(source_sha256=original, winding_before=invalid, changed=list(r['changes']),
                  checks=notes, report=str(out/'audit.json'), visual_review='pending',
                  hashes=hashes(out,[f.name for f in out.iterdir()]))
    write(out/'review.json',result)
    return result
