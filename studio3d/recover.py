"""Inspect available local evidence, run the cheapest applicable recovery and reopen derivatives."""
from pathlib import Path
import time
from .base import ROOT, require, root_dir, digest, write, read, hashes, invoke, blender, Missing


def acquire(source):
    if source.is_file():
        return ('motion' if source.suffix.lower() in ('.mov','.mp4') else 'cutout'),{'source':source}
    require(source.is_dir(),'Provide an image, clip or stereo folder')
    files={}
    for key,names in [('left',['left.png','left.jpg','im0.png']),
                      ('right',['right.png','right.jpg','im1.png']),
                      ('changed',['changed.png','changed.jpg','im1L.png']),
                      ('camera',['camera.json','calib.txt'])]:
        hits=[root_dir(source/n) for n in names if (source/n).is_file()]
        require(len(hits)<=1,'Ambiguous '+key+' files')
        if hits:files[key]=hits[0]
    if (source/'capture.json').is_file():
        from .base import path
        require(not files,'Separate a light stack from stereo inputs')
        job=root_dir(source/'capture.json')
        frames=read(job)['frames']
        require(isinstance(frames,list) and 6<=len(frames)<=12,'Supply 6–12 calibrated lights')
        paths=[path(source,r['image']) for r in frames]
        require(len(set(paths))==len(paths) and all(p.is_file() for p in paths),'Supply distinct registered images')
        return 'plate',dict(job=job,**{f'light{i}':v for i,v in enumerate(paths)})
    require('left' in files,'Supply left.png or im0.png for stereo, or capture.json with a neutral chart and known lighting. See docs/RECOVER.md')
    if len(files)==1:
        return 'cutout',{'source':files['left']}
    return 'stereo',files


def load(file):
    from PIL import Image
    import numpy as np
    require(file.stat().st_size<=64*1024**2,'Image exceeds 64 MiB')
    with Image.open(file) as im:
        require(im.format in ('PNG','JPEG') and min(im.size)>=96 and im.width*im.height<=24000000,
                'Use 96 px minimum PNG/JPEG, up to 24 MP')
        require(im.getexif().get(274,1)==1,'Normalize orientation and camera calibration first')
        return np.array(im.convert('RGB'))


def save(file,pixels):
    from PIL import Image
    Image.fromarray(pixels).save(file)


def stereo(files,out):
    from .recovery_stereo import calibration,reconstruct,parts,refine
    import cv2 as cv
    import numpy as np
    if 'camera' not in files or not ('right' in files or 'changed' in files):
        return dict(status='acquire',next='Add a level rectified right.png, camera.json with pixel intrinsics and measured baseline. No metric solve from one view.')
    rgb=load(files['left'])
    cam=calibration(files['camera'],rgb.shape[:2][::-1])
    size=(cam['width'],cam['height'])
    images=[]
    full_right=None
    for role in ('changed','right'):
        if role in files:
            other=load(files[role])
            require(other.shape==rgb.shape,'Rectify both images to identical dimensions')
            if role=='right': full_right=other
            images.append((role,cv.resize(other,size,interpolation=cv.INTER_AREA)))
    left=cv.resize(rgb,size,interpolation=cv.INTER_AREA)
    # A matched pair normally gives cleaner surfaces than unrestricted
    # fusion. Only spend a second geometry pass if correspondence is weak.
    first,d,which,report=reconstruct(left,images[-1:],cam)
    from .epipolar import diagnose,shift_view,localize
    scan=diagnose(left,images[-1][1],cam)
    bias=0
    if scan['decision']=='recalibrate':
        return dict(**report,camera=cam,scanlines=scan,status='acquire',next='Vertical residuals disagree. Re-rectify using measured intrinsics and extrinsics.')
    if scan['decision']=='retry':
        bias=scan['vertical_bias_px']
        aligned=[(role,shift_view(im,bias,size[1])) for role,im in images]
        trial=reconstruct(left,aligned[-1:],cam)
        scan['before']=report['consistency_coverage']
        scan['after']=trial[3]['consistency_coverage']
        if scan['after']<=scan['before']+.03:
            return dict(**report,camera=cam,scanlines=scan,status='acquire',next='Registration did not improve matching sufficiently. Inspect the rig. No corrected mesh retained.')
        first,d,which,report=trial
        images=aligned
        if full_right is not None:full_right=shift_view(full_right,bias,size[1])
        scan['decision']='corrected'
    if len(images)==2 and report['consistency_coverage']<.55 and not bias:
        retry=reconstruct(left,images,cam)
        if retry[3]['consistency_coverage']>report['consistency_coverage']+.05:
            previous=report
            first,d,which,report=retry
            report['previous']=previous
        else:
            report['rejected']=retry[3]
    report.update(camera=cam,scanlines=scan)
    if report['consistency_coverage']<.18:
        return dict(**report,status='acquire',next='Insufficient corresponding edges. Check order and vertical alignment or recapture under diffuse light.')
    z,labels,info=parts(d,cam)
    np.save(out/'unfiltered.npy',d,allow_pickle=False)
    updated=refine(d,labels,info)
    d=np.where((updated+cam['doffs']>1)&(updated>.5),updated,d)
    from .recovery_witness import inspect_scale,overflow_witness
    # Per-pixel estimates may be more accurate yet produce a rougher normal
    # field. Preserve the prior smoothed surface at all existing samples; only
    # corroborated new support may extend its footprint. Keep the measured
    # channel separately for metrology and never sell it as a photometric win.
    surface_disparity=d.copy()
    d,classes,report['detail_witness']=inspect_scale(rgb,full_right,d,which,cam)
    matched_work=next((im for role,im in images if role=='right'),None)
    d,classes,report['overflow_witness']=overflow_witness(left,matched_work,d,classes,cam)
    if bias:
        # Neither planar inference nor the finer pass can validate cropped rows.
        rows=np.arange(d.shape[0])+bias
        invalid=(rows<3)|(rows>d.shape[0]-4)
        for arr in (first,d,classes,surface_disparity,which,labels):arr[invalid]=0
        scan['masked_rows']=int(invalid.sum())
    report['inspect_first']=localize(d,classes)
    report['coverage']=float((d>0).mean())
    np.save(out/'support-class.npy',classes,allow_pickle=False)
    new=classes>=4
    surface_disparity[new]=d[new]
    np.save(out/'surface-disparity.npy',surface_disparity,allow_pickle=False)
    report['native_surface_policy']='Preserve existing surface; add corroborated measurements only in formerly missing cells.'
    if new.any():
        info.append(dict(role='additional corroborated fragments',pixels=int(new.sum()),
                         median_m=float(np.median(cam['fx']*cam['baseline_m']/(d[new]+cam['doffs'])))))
        labels[new]=len(info)
    z=np.divide(cam['fx']*cam['baseline_m'],surface_disparity+cam['doffs'],out=np.zeros_like(d),where=surface_disparity>0)
    initial=np.divide(cam['fx']*cam['baseline_m'],first+cam['doffs'],out=np.zeros_like(d),where=first>0)
    np.savez_compressed(out/'surfaces.npz',depth=z,initial=initial,labels=labels,colors=left)
    np.save(out/'disparity.npy',d,allow_pickle=False)
    np.save(out/'first.npy',first,allow_pickle=False)
    save(out/'routes.png',which*50)
    ref=max(1,np.percentile(d,99))
    def preview(d):
        viz=cv.applyColorMap(np.clip(d*245/ref,0,255).astype('uint8'),cv.COLORMAP_TURBO)[:,:,::-1].copy()
        viz[d==0]=0
        return viz
    save(out/'depth-comparison.png',np.hstack([preview(first),preview(d)]))
    save(out/'parts.png',cv.applyColorMap(labels*27,cv.COLORMAP_TURBO)[:,:,::-1]*(labels[:,:,None]>0))
    write(out/'scene.json',dict(camera=cam,parts=info))
    if len(images)==2:
        from .recovery_light import lighting
        report['illumination']=lighting(images[1][1],images[0][1],d,z,cam,out)
    return dict(**report,parts=info,status='partial',next='Review unsupported black regions in depth-comparison.png. Acquire a wider baseline or extra angle before closing surfaces.')


def native(out,mode):
    for stage in ('build','verify'):
        log=invoke([blender(),'-b','--factory-startup','--disable-autoexec','-t','4','--python-exit-code','1',
                    '-P',ROOT/'adapters'/'recovery_native.py','--',out,mode,stage],180)
        (out/(stage+'.log')).write_text(log,encoding='utf8')
    return read(out/'native.json')


def run(source,out,dry=False,measure=False,**options):
    mode,files=acquire(root_dir(source))
    require(options.get('flat') is None or mode=='cutout','--flat-mm applies to single planar photos only')
    require(options.get('anchor') is None or mode=='motion','--anchor applies to a clip only')
    base_z=options.get('base_z')
    if base_z is not None:
        import math
        require(mode=='stereo' and math.isfinite(base_z),'Opening fit requires calibrated stereo and a finite independent floor elevation')
        request=root_dir(Path(source)/'landmarks.json')
        require(request.is_file(),'Add landmarks.json with pixels for spring_left, spring_right and crown, plus camera_to_world. Use work pixels from scene.json.')
        files['landmarks']=request
    out=root_dir(out)
    require(not out.exists(),'Use a fresh output directory')
    require(all(p.stat().st_size<=128*1024**2 for p in files.values()),'Input exceeds 128 MiB')
    started=time.monotonic()
    report=dict(mode=mode,inputs={k:digest(v) for k,v in files.items()},visual_acceptance='unverified')
    tracks=options.get('tracks')
    require(not tracks or (mode=='motion' and options.get('anchor') is None),'Use --track on a clip without --anchor')
    require(not options.get('chroma') or tracks,'--color-center requires --track')
    shape=options.get('shape',False)
    require(not shape or (tracks and not options.get('chroma')),'Use --shape-center with --track alone.')
    if tracks:
        anchors={k:[float(x),float(y)] for k,x,y in tracks}
        require(1<=len(anchors)==len(tracks)<=8 and all(0<x<1 and 0<y<1 for x,y in anchors.values()),'Use distinct names and normalized interior coordinates')
        mode=report['mode']='tracks'
    guide={
        'stereo':'Rectified pair, measured baseline and intrinsics. Check scanlines, unsupported regions and metric landmarks before modeling.',
        'motion':'Inspect cuts. Repeat --track ID X Y for visible centers divided by first frame width and height.',
        'tracks':('Mark a compact saturated object center. Split at cuts. Check shape-return against independent frames. Compare --color-center in a fresh output when the outline merges with its surroundings.'
                  if shape else 'Use distinct interior patches. For rotating compact colored objects retry --shape-center if the desired point is the silhouette center. Check gaps before animating.'),
        'plate':'Use a calibrated static light stack with a neutral tile. Inspect supported.png and shadow-frequency.png. Use native swatches for glossy surfaces.',
        'cutout':'Use a plain background. For a measured planar part add --flat-mm WIDTH THICKNESS. Otherwise only masks are justified.'}
    if dry:return dict(**report,writes=0,guide=guide[mode],executes='measurement only' if measure or mode=='plate' else 'measurement then Blender if supported')
    if mode=='plate':
        from .plate_material import recover
        result=recover(files['job'],out,suggest_normals=True)
        require(report['inputs']=={k:digest(v) for k,v in files.items()},'Capture changed during fitting')
        report.update(status='partial' if result['coverage']>=.75 else 'acquire',coverage=result['coverage'],
                      next=guide[mode],seconds=time.monotonic()-started,hashes=hashes(out,[p.name for p in out.iterdir()]))
        write(out/'report.json',report)
        return int(report['status']=='acquire'),report
    try:
        import cv2 as cv
    except ImportError as exc:
        raise Missing('Use a Python environment with OpenCV, NumPy and Pillow. See docs/RECOVER.md.') from exc
    if mode=='tracks':
        from .motion_tracks import run as track
        result=track(files['source'],out,anchors,native=not measure,chroma=options.get('chroma',False),shape=shape)
        if shape:
            timeline=read(out/'timeline.json')
            result['gaps']={}
            for key in anchors:
                missing=[]
                for row in timeline['track']:
                    o=row['observations'][key]
                    if 'xy' in o:continue
                    if missing and missing[-1]['end']+1==row['frame'] and missing[-1]['state']==o['state']:
                        missing[-1]['end']=row['frame']
                    else:
                        missing.append(dict(start=row['frame'],end=row['frame'],state=o['state']))
                result['gaps'][key]=missing
            if any(g['state']=='reseed' for seq in result['gaps'].values() for g in seq):
                guide[mode]='Split at the first reseed frame and mark a visible center in a fresh clip. Do not interpolate the gap.'
        report.update(result,seconds=time.monotonic()-started,next=guide[mode])
        report['status']='partial' if all(n>1 for n in result['tracked'].values()) else 'acquire'
        write(out/'report.json',report)
        return int(report['status']=='acquire'),report
    cv.setNumThreads(2)
    cv.setRNGSeed(41)
    out.mkdir(parents=True)
    report.update(opencv=cv.__version__,status='failed')
    try:
        if mode=='stereo':
            result=stereo(files,out)
        elif mode=='motion':
            from .recovery_motion import analyze
            result=analyze(files['source'],out,options.get('anchor'))
        else:
            from .recovery_cutout import isolate
            result=isolate(load(files['source']),out,options.get('flat'))
        require(report['inputs']=={k:digest(v) for k,v in files.items()},'Input changed during acquisition')
        report.update(result)
        if base_z is not None and (out/'scene.json').exists():
            from .recovery_landmarks import sample_landmarks
            from .pointed_masonry import from_observations
            from .masonry_build import main as build_masonry
            spec=read(files['landmarks'])
            packet=sample_landmarks(out,spec['pixels'],spec.get('camera_to_world'))
            write(out/'landmarks.json',packet)
            try:
                opening,frame=from_observations(packet,base_z)
            except ValueError as err:
                report.update(status='acquire',next=str(err)+'. Review landmarks.json. Retain the partial stereo result and acquire another angle.')
            else:
                report.update(opening=vars(opening),registration=frame,next='Check the measured crown, side view and designed masonry depth. Fit assumes a symmetric pointed opening.')
                if not measure:
                    report['masonry']=build_masonry(['--landmarks',str(out/'landmarks.json'),'--base-z',str(base_z),
                        '--out',str(out/'opening'),'--views','three-quarter','rake'])
                    report['opening_hashes']=hashes(out/'opening',[p.name for p in (out/'opening').iterdir() if p.is_file()])
        elif not measure and (out/'scene.json').exists():
            report['readback']=native(out,mode)
    except Exception as exc:
        report.update(status='failed',reason=str(exc))
        raise
    finally:
        report.update(seconds=round(time.monotonic()-started,3),
                      hashes=hashes(out,[f.name for f in out.iterdir() if f.is_file()]))
        write(out/'report.json',report)
    short={k:report[k] for k in ('mode','status','next','initial_coverage','coverage','seconds','visual_acceptance') if k in report}
    return (1 if report['status']=='acquire' else 0),dict(**short,report=str(out/'report.json'))
