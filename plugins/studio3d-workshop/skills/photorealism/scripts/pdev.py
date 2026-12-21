#!/usr/bin/env python3
"""Offline photorealistic development utilities; Python 3.10+."""
import argparse, csv, hashlib, importlib.util, json, math, re, shutil, statistics, sys, zipfile
from pathlib import Path


def digest(path):
    with path.open('rb') as f:
        h=hashlib.sha256()
        for chunk in iter(lambda:f.read(1024*1024),b''): h.update(chunk)
    return h.hexdigest()


def safe(root, value):
    if not isinstance(value,str) or not value.strip(): raise ValueError('Empty or invalid relative path')
    p=Path(value)
    if p.is_absolute() or p.drive or '..' in p.parts or '\\' in value or ':' in value: raise ValueError(f'Unsafe path: {value}')
    result=root/p
    if not result.resolve().is_relative_to(root.resolve()): raise ValueError(f'Path escapes project: {value}')
    for parent in [result,*result.parents]:
        if parent==root: break
        if parent.is_symlink() or (hasattr(parent,'is_junction') and parent.is_junction()): raise ValueError(f'Symlink not permitted: {parent}')
    return result


def load(path):
    with Path(path).open(encoding='utf-8-sig') as f: return json.load(f)


def output(data,path=None):
    text=json.dumps(data,indent=2,allow_nan=False)
    if path:
        p=Path(path); p.parent.mkdir(parents=True,exist_ok=True); p.write_text(text+'\n',encoding='utf-8')
    print(text)


def doctor(a):
    tools=['codex','git','blender','UnrealEditor','Unity','godot','node','npm','uv','uvx','ffmpeg','ffprobe','nvidia-smi','cmake']
    output({'python':sys.version.split()[0],'tools_on_path':{t:shutil.which(t) for t in tools},'pillow_available':importlib.util.find_spec('PIL') is not None,'note':'PATH discovery only; no tools executed.'})
    return 0


def init(a):
    root=Path(a.project).resolve()
    if not root.is_dir(): raise ValueError('Project must be an existing directory')
    dest=safe(root,'.photorealism'); dest.mkdir(exist_ok=True)
    created=[]; skipped=[]
    for file in sorted((Path(__file__).resolve().parent.parent/'templates').iterdir()):
        if a.lean and file.name not in ('PROJECT_STATE.md','TASK.md'): continue
        target=safe(root,'.photorealism/'+file.name)
        if target.exists(): skipped.append(file.name); continue
        with target.open('xb') as f: f.write(file.read_bytes())
        created.append(file.name)
    output({'created':created,'preserved':skipped,'destination':str(dest)})
    return 0


def asset_audit(a):
    root=Path(a.project).resolve(); data=load(a.manifest); errors=[]; warnings=[]; seen=set()
    assets=data.get('assets')
    if not isinstance(assets,list): raise ValueError('assets must be a list')
    if not assets: warnings.append('Empty manifest; no assets audited')
    for i, item in enumerate(assets):
        if not isinstance(item,dict): errors.append(f'{i}: expected object'); continue
        label=item.get('path',f'row {i}')
        for k in ('path','source_url','author','license','redistribution','sha256','attribution'):
            if not isinstance(item.get(k),str) or not item[k].strip(): errors.append(f'{label}: missing {k}')
        if not str(item.get('source_url','')).startswith(('https://','http://')): errors.append(f'{label}: source URL must be HTTP(S)')
        if item.get('redistribution') not in ('allowed','restricted','unknown'): errors.append(f'{label}: invalid redistribution status')
        elif item['redistribution']!='allowed': warnings.append(f'{label}: redistribution {item["redistribution"]}')
        try:
            path=safe(root,item.get('path'))
            if path in seen: errors.append(f'{label}: duplicate path')
            seen.add(path)
            if not path.is_file(): errors.append(f'{label}: file missing'); continue
            if not re.fullmatch('[0-9a-fA-F]{64}',str(item.get('sha256',''))) or digest(path)!=str(item.get('sha256')).lower(): errors.append(f'{label}: SHA256 mismatch')
        except ValueError as e: errors.append(str(e))
    report({'assets':len(assets),'errors':errors,'warnings':warnings,'note':'Metadata and hash checks only; no legal verification.'},a.compact)
    return 2 if errors else 0


def matched_controls(paths, images, size, change):
    from studio3d.production_evidence import KEYS, named, read_json, validate_controls
    records = []
    for path, image in zip(paths, images, strict=True):
        record = read_json(Path(path))
        if not isinstance(record, dict) or not all(named(record.get(k)) for k in ('scene_id','render_id')):
            raise ValueError('Capture requires valid scene and render identifiers')
        validate_controls(record, record['scene_id'], record['render_id'], digest(Path(image)), list(size))
        records.append(record)
    fields = ('scene_id', *KEYS, 'transform', 'units', 'lens_mm', 'shift_x', 'shift_y')
    mismatch = [key for key in fields if key != change and records[0].get(key) != records[1].get(key)]
    if mismatch:
        raise ValueError('Unmatched captures: '+', '.join(mismatch))
    return [r['render_id'] for r in records]


def compare(a):
    try: from PIL import Image, ImageChops, ImageDraw, ImageStat
    except ImportError: raise ValueError('Pillow is required: python -m pip install Pillow')
    with Image.open(a.baseline) as im: before=im.convert('RGB')
    with Image.open(a.revised) as im: after=im.convert('RGB')
    if before.size!=after.size: raise ValueError('Images must have identical dimensions; no automatic alignment')
    if a.change and not a.captures:
        raise ValueError('--change requires --captures')
    controls = matched_controls(a.captures, (a.baseline,a.revised), before.size, a.change) if a.captures else None
    w,h=before.size
    regions = {}
    for label, left, top, right, bottom in a.region or []:
        box = tuple(map(int,(left,top,right,bottom)))
        if label in regions or not (0 <= box[0] < box[2] <= w and 0 <= box[1] < box[3] <= h):
            raise ValueError('Use unique region labels and in-frame pixel bounds')
        regions[label] = box
    diff=ImageChops.difference(before,after); hist=diff.histogram(); n=w*h*3
    mae=sum((i%256)*v for i,v in enumerate(hist))/n
    mse=sum((i%256)**2*v for i,v in enumerate(hist))/n
    metrics={'width':w,'height':h,'mae_rgb_0_255':mae,'rmse_rgb_0_255':math.sqrt(mse),'psnr_db':None if mse==0 else 10*math.log10(255**2/mse),'identical':mse==0,'baseline_sha256':digest(Path(a.baseline)),'revised_sha256':digest(Path(a.revised)),'note':'Pixel-change metrics, not realism or perceptual quality scores.'}
    metrics.update(alignment='matched controls' if controls else 'dimensions only', renders=controls,
                   intentional_change=a.change, regions={})
    out=Path(a.out); out.mkdir(parents=True,exist_ok=True)
    for index, (label, box) in enumerate(regions.items()):
        crops = [image.crop(box) for image in (before, after)]
        width, height = crops[0].size
        pair = Image.new('RGB',(width*2,height))
        for column, crop in enumerate(crops):
            pair.paste(crop,(column*width,0))
        file = f'region-{index}.png'
        pair.save(out/file)
        metrics['regions'][label] = dict(box=box, file=file,
            mean_luma=[ImageStat.Stat(c.convert('L')).mean[0] for c in crops],
            mae_rgb_0_255=sum(ImageStat.Stat(diff.crop(box)).mean)/3)
    sheet=Image.new('RGB',(w*2,h+26),(28,28,28)); sheet.paste(before,(0,26)); sheet.paste(after,(w,26)); d=ImageDraw.Draw(sheet); d.text((5,5),'BASELINE',fill='white'); d.text((w+5,5),'REVISED',fill='white'); sheet.save(out/'comparison.png')
    diff.point(lambda x:min(255,x*4)).save(out/'difference-x4.png'); output(metrics,out/'metrics.json'); return 0


def percentile(values,q):
    v=sorted(values); i=(len(v)-1)*q; lo=int(i); hi=min(lo+1,len(v)-1); return v[lo]+(v[hi]-v[lo])*(i-lo)


def profile(a):
    if not math.isfinite(a.budget_ms) or a.budget_ms<=0: raise ValueError('Budget must be positive and finite')
    frames=[]; vram=[]
    with Path(a.csv).open(newline='',encoding='utf-8-sig') as f:
        reader=csv.DictReader(f)
        if not reader.fieldnames or 'frame_ms' not in reader.fieldnames: raise ValueError('CSV requires frame_ms header')
        for i,row in enumerate(reader,2):
            ms=float(row['frame_ms']);
            if not math.isfinite(ms) or ms<=0: raise ValueError(f'Invalid frame time at line {i}')
            frames.append(ms)
            if row.get('vram_mib') not in ('',None):
                m=float(row['vram_mib']);
                if not math.isfinite(m) or m<0: raise ValueError(f'Invalid VRAM at line {i}')
                vram.append(m)
    if not frames: raise ValueError('No frame samples')
    misses=sum(x>a.budget_ms for x in frames)
    output({'samples':len(frames),'mean_frame_ms':statistics.mean(frames),'fps_from_mean_frame_time':1000/statistics.mean(frames),'median_ms':statistics.median(frames),'p95_ms':percentile(frames,.95),'p99_ms':percentile(frames,.99),'max_ms':max(frames),'budget_ms':a.budget_ms,'budget_misses':misses,'budget_miss_percent':100*misses/len(frames),'peak_vram_mib':max(vram) if vram else None,'vram_samples':len(vram),'source_sha256':digest(Path(a.csv))},a.out)
    return 0


def gate(a):
    root=Path(a.project).resolve(); data=load(a.manifest); errors=[]
    def required_text(obj,key,label):
        if not isinstance(obj.get(key),str) or not obj[key].strip(): errors.append(f'{label}: missing {key}')
    def evidence(obj,key,label):
        try:
            path=safe(root,obj.get(key))
            if not path.is_file() or path.stat().st_size==0: errors.append(f'{label}: missing/empty {key}')
        except ValueError as e: errors.append(f'{label}: {e}')
    for key in ('baseline_commit','candidate_commit','comparison_settings'): required_text(data,key,'manifest')
    for group in ('views','criteria','protected_checks'):
        rows=data.get(group)
        if not isinstance(rows,list) or not rows: errors.append(f'{group}: nonempty list required'); continue
        ids=set()
        for row in rows:
            if not isinstance(row,dict): errors.append(f'{group}: expected object'); continue
            label=f'{group}/{row.get("id","?")}'
            required_text(row,'id',label)
            rid=str(row.get('id',''))
            if rid in ids: errors.append(f'{label}: duplicate ID')
            ids.add(rid)
            if group=='views':
                evidence(row,'baseline',label); evidence(row,'revised',label)
                if row.get('baseline')==row.get('revised'): errors.append(f'{label}: baseline and revised paths must differ')
            else:
                if row.get('status')!='pass': errors.append(f'{label}: not passed')
                if group=='criteria':
                    required_text(row,'reviewer',label); required_text(row,'notes',label)
                else: evidence(row,'evidence',label)
    perf=data.get('performance')
    if not isinstance(perf,dict) or not isinstance(perf.get('required'),bool): errors.append('performance.required must be boolean')
    elif perf['required']:
        if perf.get('status')!='pass': errors.append('performance: not passed')
        evidence(perf,'report','performance')
    report({'complete':not errors,'errors':errors,'note':'Checks evidence presence and declared review status only, not visual truth.'},a.compact); return 2 if errors else 0


def package(a):
    root=Path(a.project).resolve(); dest=Path(a.out).resolve(); files={}
    if dest.exists(): raise ValueError('Output already exists')
    blocked={'.git','.env','credentials','secrets','node_modules','__pycache__','.ssh'}
    for entry in a.include:
        src=safe(root,entry)
        if not src.exists(): raise ValueError(f'Include missing: {entry}')
        candidates=[src] if src.is_file() else list(src.rglob('*'))
        for p in candidates:
            rel=p.relative_to(root).as_posix(); safe(root,rel)
            if p.is_symlink(): raise ValueError(f'Symlink not permitted: {rel}')
            if not p.is_file(): continue
            parts=[x.lower() for x in p.relative_to(root).parts]
            if any(x in blocked or x.startswith('.env.') for x in parts) or p.suffix.lower() in {'.pem','.key','.pfx','.p12'}: raise ValueError(f'Potentially sensitive path: {rel}')
            if rel=='SHA256SUMS.txt' or p.resolve()==dest: raise ValueError(f'Reserved or recursive path: {rel}')
            files[rel]=p
    if not files: raise ValueError('No files selected')
    dest.parent.mkdir(parents=True,exist_ok=True)
    try:
        with zipfile.ZipFile(dest,'x',compression=zipfile.ZIP_DEFLATED) as z:
            hashes=[]
            for rel,p in sorted(files.items()):
                # Hash the bytes actually written, avoiding a second read of mutable files.
                h=hashlib.sha256()
                with p.open('rb') as f,z.open(rel,'w',force_zip64=True) as w:
                    for chunk in iter(lambda:f.read(1024*1024),b''): h.update(chunk); w.write(chunk)
                hashes.append(f'{h.hexdigest()}  {rel}')
            z.writestr('SHA256SUMS.txt','\n'.join(hashes)+'\n')
        with zipfile.ZipFile(dest) as z:
            if z.testzip(): raise ValueError('ZIP CRC verification failed')
    except Exception:
        # Leave a partial file for inspection rather than remove a potentially concurrent output.
        raise
    output({'archive':str(dest),'files':len(files),'sha256':digest(dest)}); return 0


def report(data, compact):
    if compact:
        for key in ('errors','warnings'):
            if key in data:
                data[key+'_count']=len(data[key])
                data[key]=[s[:180] for s in data[key][:3]]
    output(data)


def stamp(a):
    root=Path(a.project).resolve()
    if not a.settings.strip(): raise ValueError('Specify capture settings')
    files={}
    for name in a.include:
        path=safe(root,name)
        if not path.is_file() or not path.stat().st_size:
            raise ValueError(f'Missing or empty file: {name}')
        files[name]=digest(path)
    current={'settings':a.settings,'files':files}
    if a.out:
        with Path(a.out).open('x',encoding='utf-8') as f:
            json.dump(current,f,sort_keys=True,indent=2)
        output({'recorded':len(files)})
        return 0
    previous=load(a.against)
    old=previous['files']
    changed=sorted(k for k in files.keys() | old.keys() if files.get(k)!=old.get(k))
    match=current==previous
    output({'match':match,'settings_changed':previous['settings']!=a.settings,
            'changed_count':len(changed),'examples':changed[:5]})
    return 0 if match else 1


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__); sub=p.add_subparsers(required=True)
    def command(name,func,options):
        c=sub.add_parser(name); c.set_defaults(func=func)
        for flag,kw in options: c.add_argument(flag,**kw)
        if name in ('asset-audit','gate'):
            c.add_argument('--compact',action='store_true')
        return c
    req={'required':True}; project=('--project',req); manifest=('--manifest',req)
    command('compare', compare, [(x,req) for x in ('--baseline','--revised','--out')] + [
        ('--captures',dict(nargs=2,metavar=('BASE_JSON','REVISED_JSON'),help='verify production capture controls and image hashes')),
        ('--change',dict(choices=['lighting_id','exposure_ev'],help='allow one intentional control change')),
        ('--region',dict(nargs=5,action='append',metavar=('LABEL','LEFT','TOP','RIGHT','BOTTOM'),help='compare one crop in pixels, repeat for protected details'))])
    command('doctor',doctor,[]); command('init',init,[project,('--lean',{'action':'store_true'})]); command('asset-audit',asset_audit,[project,manifest]); command('profile',profile,[('--csv',req),('--budget-ms',{'type':float,'default':16.67}),('--out',{})]); command('gate',gate,[project,manifest]); command('package',package,[project,('--out',req),('--include',{'action':'append','required':True})])
    c=command('stamp',stamp,[project,('--settings',req),('--include',{'action':'append','required':True})])
    mode=c.add_mutually_exclusive_group(required=True)
    mode.add_argument('--out')
    mode.add_argument('--against')
    import routing
    routing.register(sub, output, load, safe, digest)
    a=p.parse_args(argv)
    try: return a.func(a)
    except (OSError,ValueError,TypeError,KeyError,AttributeError,zipfile.BadZipFile,ImportError,RuntimeError,OverflowError,IndexError,ZeroDivisionError) as e:
        print(f'Error: {e}',file=sys.stderr); return 2

if __name__=='__main__': sys.exit(main())
