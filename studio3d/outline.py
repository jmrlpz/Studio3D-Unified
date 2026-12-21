"""Conservative background recovery and registered horizontal visual hulls."""
import shutil
import time

import numpy as np
from PIL import Image, ImageFilter

from .base import ROOT, blender, digest, invoke, read, require, root_dir, write
from .trace import load


def segment(rgb, close=False, video=False):
    h, w = rgb.shape[:2]
    y, x = np.mgrid[-1:1:complex(h), -1:1:complex(w)]
    design = np.stack([x, y, np.ones_like(x)], -1)
    border = np.maximum(abs(x), abs(y)) > .96
    fit = np.linalg.lstsq(design[border], rgb[border], rcond=None)[0]
    residual = np.linalg.norm(rgb - design @ fit, axis=2)
    threshold = max(5., 1.7 * np.percentile(residual[border], 99.5))
    masks = []
    for factor in (1., 1.6):
        im = Image.fromarray((residual > threshold * factor).astype('uint8')*255)
        masks.append(np.asarray(im.filter(ImageFilter.MedianFilter(3))) > 0)
    mask, core = masks
    if close:
        im = Image.fromarray(mask.astype('uint8')*255)
        mask = np.asarray(im.filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.MinFilter(3)))>0
    require(mask.mean() > .035 and core.sum() >= .94*mask.sum(),
            'Unstable foreground. Lock exposure and use a contrasting matte backing.')
    rows, cols = np.where(mask)
    require(min(rows.min(), cols.min(), h-1-rows.max(), w-1-cols.max()) >= 4,
            'Edge contamination. Leave a clear margin.')
    fringe,specks = [],[]
    if video:
        # Discard only weak, fragmented terminal rows adjacent to a strong section.
        # Never join islands or fill an interior opening.
        for y0,step in [(rows.min(),1),(rows.max(),-1)]:
            x0 = np.flatnonzero(mask[y0])
            if np.any(np.diff(x0)>1):
                inner = mask[y0+step]
                contrast = np.median(residual[y0+step,inner]) if inner.any() else 0
                require(contrast>5*threshold and np.median(residual[y0,x0])<.45*contrast and residual[y0,x0].max()<contrast
                        and inner[x0].mean()>.9, 'Ambiguous cap. Inspect raw frame and recapture losslessly.')
                mask[y0] = False
                fringe.append(int(y0))
        # Single weak edge speck beyond a gap, never bridge the gap.
        for y0 in np.flatnonzero(mask.any(1)):
            xs=np.flatnonzero(mask[y0])
            if len(xs)>8:
                for edge in (xs,xs[::-1]):
                    if abs(edge[1]-edge[0])==2 and residual[y0,edge[0]]<3*threshold:
                        mask[y0,edge[0]]=False
                        specks.append([int(edge[0]),int(y0)])
        rows = np.where(mask)[0]
        require(mask.sum()>.99*len(cols), 'Excessive fringe loss. Supply lossless frames.')
    band = mask[rows.min():rows.max()+1]
    width = w-band.argmax(1)-band[:, ::-1].argmax(1)
    require(band.any(1).all() and np.min(band.sum(1)/width) >= .95,
            'Split or hollow silhouette. Isolate one solid subject or supply registered masks.')
    if video:
        # Median filtering can conceal thin through-slots. Veto raw background
        # inside the two-pixel boundary margin even if the filtered row is solid.
        interior=np.asarray(Image.fromarray(mask.astype('uint8')).filter(ImageFilter.MinFilter(5)))>0
        require(not np.any(interior & (residual<=threshold)),
                'Possible narrow opening. Inspect raw frame or provide higher resolution.')
        require(np.all(band.sum(1)==width),'Interior opening. Use native modeling or inspect lossless masks.')
    return mask, dict(fringe_rows=fringe,edge_specks=specks,threshold=float(threshold), stability=float(core.sum()/mask.sum()),
                      background_rgb=fit[2].tolist())


def retry(rgb):
    from .trace import observe
    mask, evidence = segment(rgb, close=True)
    evidence['closing_px'] = 3
    binary = np.repeat(np.where(mask, 0., 255.)[..., None], 3, axis=2)
    return observe(binary), evidence, binary.astype('uint8')


def appearance(rgb, mask):
    samples = rgb[mask]/255.
    value = samples.mean(1)
    mid = np.median(samples, axis=0)
    signal = np.percentile(value, 98) - np.median(value)
    return dict(display_rgb=mid.tolist(), clipped=float((samples.max(1)>=.99).mean()),
                highlight_tail=float(signal), dark=float((value<.025).mean()),
                highlight_warning=bool(signal>.25),
                interpretation='Display proxy only. Reflections, texture and lighting are confounded. Capture polarized diffuse and grazing-light pairs for BRDF or relief.')


def decode(src,out):
    from .base import parse
    common=['-v','error','-protocol_whitelist','file','-f','mov']
    require(src.suffix.lower() in ('.mov','.mp4'), 'Supply a local MP4/MOV')
    info=parse(invoke(['ffprobe',*common,'-select_streams','v:0','-read_intervals','%+#50',
        '-show_entries','stream=width,height,nb_frames:frame=best_effort_timestamp_time','-of','json',src],30))
    stream=info['streams'][0]
    times=np.array([float(f['best_effort_timestamp_time']) for f in info['frames']])
    n=len(times)
    require(8<=n<=48 and n%2==0 and n==int(stream.get('nb_frames',0)) and
            max(stream['width'],stream['height'])<=960 and np.min(np.diff(times))>0 and
            np.ptp(np.diff(times))<.01*np.mean(np.diff(times)),
            'Export 8..48 even, equally timed frames up to 960 px. Omit duplicate endpoint.')
    invoke(['ffmpeg',*common,'-i',src,'-map','0:v:0','-fps_mode','passthrough','-frames:v','49',out/'raw-%02d.png'],60)
    paths=sorted(out.glob('raw-*.png'))
    require(len(paths)==n,'Decode mismatch. Export lossless PNG frames.')
    return paths


def measure_video(images,out):
    records, measured=[],[]
    for i,rgb in enumerate(images,1):
        try:
            mask,stats=segment(rgb,video=True)
            Image.fromarray(mask).save(out/f'checked-{i:02}.png')
            measured.append((mask,stats))
            records.append(dict(frame=i,status='trimmed' if stats['fringe_rows'] or stats['edge_specks'] else 'clean',**stats))
        except ValueError as exc:
            records.append(dict(frame=i,status='hold',reason=str(exc)))
    write(out/'frames.json',records)
    require(len(measured)==len(images),'Inspect held raw frames in frames.json. Recapture losslessly against a contrasting backdrop. Model openings separately.')
    return measured


def reconstruct(images,measured=None):
    # Known full turn, equal increments. Last view is never used in the fit.
    n = len(images)
    require(8 <= n <= 48 and n%2 == 0, 'Supply 8–48 even, equally spaced full-turn views without repeated endpoint.')
    h,w = images[0].shape[:2]
    notes, bounds, masks = [], [], []
    for i,rgb in enumerate(images):
        require(rgb.shape == images[0].shape, 'Lock crop and resolution.')
        mask, stats = measured[i] if measured else segment(rgb)
        masks.append(mask)
        rows = np.where(mask.any(1))[0]
        bounds.append((int(rows.min()), int(rows.max())))
        notes.append(stats | appearance(rgb,mask))
    require(np.max(np.ptp(bounds,axis=0))<=2, 'Vertical drift. Register all views to a fixed level axis.')
    lo,hi = np.max(np.array(bounds[:-1])[:,0]), np.min(np.array(bounds[:-1])[:,1])
    require(bounds[-1][0]<=lo and bounds[-1][1]>=hi,'Held frame fails vertical coverage.')
    require(hi-lo>=80, 'Capture at least 81 subject rows.')
    strips = np.array([m[lo:hi+1] for m in masks])
    sides = np.stack([w/2-strips[:,:,::-1].argmax(2), w/2-strips.argmax(2)],1)
    require(sides.min()>3, 'Rotation axis must pass inside every section. Check framing.')
    angles = np.arange(n)*2*np.pi/n
    rays = np.arange(128)*2*np.pi/128
    cosine = np.cos(angles[:,None]-rays)
    limits = sides[:-1].reshape(-1,hi-lo+1)
    # Suppress pixel staircases only for globally straight generators.
    # Never use the witness to choose the estimator.
    basis = np.column_stack([np.ones(hi-lo+1),np.linspace(-1,1,hi-lo+1)])
    linear = (basis @ np.linalg.lstsq(basis,limits.T,rcond=None)[0]).T
    # Median filtering rounds the cap corners. Preserve both terminal rows.
    interior = slice(1,-1)
    straight = np.max(abs(linear-limits)[:,interior],axis=1)<=1.
    limits = limits.astype(float)
    limits[straight,interior] = linear[straight,interior]
    normals = np.stack([cosine[:-1],-cosine[:-1]],1).reshape(-1,len(rays))
    radii = np.full((hi-lo+1,len(rays)),np.inf)
    for extent, normal in zip(limits,normals):
        radii = np.minimum(radii,extent[:,None]/np.maximum(normal,1e-8))
    predicted = np.array([[(radii*c).max(1),(-radii*c).max(1)] for c in cosine])
    errors = abs(predicted-sides)
    require(errors.max()<=2.5, 'Inconsistent projections. Check rotation, occluders, perspective and lighting.')
    # Summarize repeatable radial modulation after removing low-order shape.
    spectrum = np.fft.rfft(radii/radii.mean(1,keepdims=True),axis=1)/len(rays)
    freq = np.arange(4,min(n//2,24))
    modes = []
    if len(freq):
        strength = abs(spectrum[:,freq].mean(0))*2
        k = int(strength.argmax())
        if strength[k]>.02:
            modes.append(dict(cycles=int(freq[k]),relative_amplitude=float(strength[k])))
    z = np.linspace(1,0,len(radii))
    rings = np.stack([radii*np.cos(rays)/(hi-lo+1), radii*np.sin(rays)/(hi-lo+1),
                      np.broadcast_to(z[:,None],radii.shape)],-1)
    return masks, rings[::-1], dict(views=notes,held_max_px=float(errors[-1].max()),
        held_mean_px=float(errors[-1].mean()), radial_candidates=modes,
        linear_edges=int(straight.sum()),max_projection_error_px=float(errors.max()),
        median_brightness_range=float(np.ptp([np.mean(v['display_rgb']) for v in notes])),
        limitation='Convex outer sections only. Last opposite view checks consistency, not unseen depth. Facets can mimic fluting. Caps inferred.')


def run(a):
    start = time.perf_counter()
    out = root_dir(a.out)
    video=getattr(a,'video',None)
    files = [root_dir(video)] if video else [root_dir(p) for p in a.views]
    require(not out.exists() and .02<=a.height_m<=5, 'Choose fresh output and height 0.02–5 m.')
    require(video or 8<=len(files)<=48 and len(files)%2==0 and len(set(files))==len(files),
            'Use 8–48 distinct paths, even frame count.')
    engine = shutil.which(blender())
    report = dict(blender=engine, ffmpeg=shutil.which('ffmpeg'), dependencies='Pillow + NumPy',
                  visual_acceptance='unverified',height_m=a.height_m)
    if a.dry_run:
        return report | dict(writes=0,operation='measure' if a.measure or not engine else 'build')
    out.mkdir(parents=True)
    try:
        require(all(p.is_file() and p.stat().st_size<=48*1024**2 for p in files),'Check input paths and sizes.')
        report['sources'] = [digest(p) for p in files]
        paths=decode(files[0],out) if video else files
        images = [load(p).astype('uint8') for p in paths]
        masks,rings,metrics = reconstruct(images,measure_video(images,out) if video else None)
        require(report['sources']==[digest(p) for p in files],'Inputs changed.')
        report.update(metrics)
        for i,m in enumerate(masks):
            if not video:
                Image.fromarray(m).save(out/f'mask-{i:02}.png')
        write(out/'shape.json',dict(rings=(rings*a.height_m).round(8).tolist(),
              color=metrics['views'][0]['display_rgb'],height=a.height_m))
        if video:
            report['cache']=dict(shape=digest(out/'shape.json'),implementation=digest(ROOT/'studio3d/outline.py'),
                                 frames=digest(out/'frames.json'))
        report.update(status='measured',next='Review masks. Configure STUDIO3D_BLENDER to build if unavailable.')
        if engine and not a.measure:
            for stage in ('build','verify'):
                log = invoke([engine,'-b','--factory-startup','--disable-autoexec','-t','4',
                    '--python-exit-code','1','-P',ROOT/'adapters'/'outline_native.py','--',out,stage],150)
                (out/(stage+'.log')).write_text(log,encoding='utf8')
            report.update(status='review',native=read(out/'verified.json'),next='Review caps, scale and oblique silhouette.')
            decision = report['native']
            if decision['after' if decision['kept'] else 'before']['clip']>.02 or metrics['views'][0]['clipped']>.02:
                report.update(appearance_status='hold',next='Clipped channels. Reacquire bracketed exposures and inspect highlights before adopting finish.')
    except Exception as exc:
        report.update(status='hold',next=str(exc))
    report['seconds'] = time.perf_counter()-start
    write(out/'report.json',report)
    summary = {k:v for k,v in report.items() if k not in ('sources','views')}
    return (1,summary) if report['status']=='hold' else summary
