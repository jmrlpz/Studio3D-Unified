"""Evidence from one or two upright, plain-background photographs. No neural backend."""
import time
from pathlib import Path
import numpy as np
from PIL import Image, ImageOps
from .base import ROOT, require, digest, root_dir, write, read, invoke, blender, hashes


def longest(mask):
    changes = np.flatnonzero(np.diff(np.r_[0, mask, 0]))
    require(len(changes), 'No continuous subject. Use a plainer, contrasting backdrop.')
    return max(changes.reshape(-1, 2), key=lambda pair: pair[1]-pair[0])


def load(file):
    require(file.is_file() and file.stat().st_size <= 48*1024**2, 'Expected a local image under 48 MiB')
    with Image.open(file) as im:
        require(im.format in ('JPEG','PNG') and im.width*im.height <= 24000000 and
                min(im.size) >= 120, 'Use a JPEG or PNG of 120 px minimum and up to 24 MP')
        im = ImageOps.exif_transpose(im)
        im.thumbnail((960,960), Image.Resampling.LANCZOS)
        if 'A' in im.getbands() or 'transparency' in im.info:
            require(im.convert('RGBA').getchannel('A').getextrema()[0]==255,
                    'Use fit for registered alpha plates or supply an opaque photo')
        return np.asarray(im.convert('RGB'),dtype=float)


def edge_path(strength, expected):
    """Track an outer contour through weak edges without jumping to interior highlights."""
    n,w = strength.shape
    x = np.arange(w)
    value = np.minimum(strength/28,1.5) - np.minimum(abs(x-expected[:,None])/(.04*w),2.)
    value[:, :3] = -100
    value[:, -3:] = -100
    back = np.zeros_like(value,dtype=np.int16)
    step = 8
    shifts = np.arange(-step,step+1)
    for i in range(1,n):
        prev = np.pad(value[i-1],step,constant_values=-1e6)
        choices = np.lib.stride_tricks.sliding_window_view(prev,len(shifts)) - .095*abs(shifts)
        back[i] = x+shifts[choices.argmax(1)]
        value[i] += choices.max(1)
    ans = [value[-1].argmax()]
    for i in range(n-1,0,-1):
        ans.append(back[i,ans[-1]])
    return np.array(ans[::-1])


def observe(rgb):
    h,w = rgb.shape[:2]
    margin = max(4,w//22)
    # Fit side strips independently for a vertically graded sweep. Prefer the
    # nearer side for foreground estimation so a cast shadow is not a second body.
    left,right = [np.median(s,axis=1) for s in (rgb[:,:margin],rgb[:,-margin:])]
    dist = lambda x,y: np.abs(x-y).max(axis=-1)
    dl,dr = [dist(rgb,bg[:,None]) for bg in (left,right)]
    fg = np.where(np.arange(w)<w/2,dl,dr)
    core = np.median(fg[:,w//2-w//60:w//2+w//60+1],axis=1)
    active = np.convolve(core>23, np.ones(7), mode='same')>=4
    changes = np.flatnonzero(np.diff(np.r_[0,active,0])).reshape(-1,2)
    for end,start in zip(changes[:-1,1],changes[1:,0]):
        if start-end < h*.08:
            active[end:start] = True
    y0,y1 = longest(active)
    # A graded sweep can cross the object tone. Seek a nearby, coherent
    # horizontal termination in the central strip before trusting a cutoff.
    band = rgb[:,w//2-w//40:w//2+w//40]
    vertical = np.median(dist(band[2:],band[:-2]),axis=1)
    candidates = np.flatnonzero(vertical>18)+1
    ends = candidates[(candidates>=y1-3)&(candidates<y1+.11*h)]
    if len(ends):
        y1 = ends[-1]+1
    n = y1-y0
    require(n>=max(90,.36*h) and y0>=4 and y1<h-3,
            'Unclear top or base. Center the full upright subject with visible margins.')
    strip = fg[y0:y1]
    mid = w//2
    def outside(side):
        seen = side>22
        # Ignore single-pixel debris.
        seen = seen[:,:-2] & seen[:,1:-1] & seen[:,2:]
        return np.where(seen.any(1),seen.argmax(1),mid)
    l = outside(strip[:,:mid])
    r = w-outside(strip[:,::-1][:,:mid])
    central = (l>margin)&(r<w-margin)&(r-l>12)
    require(central.mean()>.55,'Side clutter or occlusion. Separate the body from its surroundings.')
    axis = np.median((l+r)[central]/2)
    require(abs(axis-mid)<w*.09,'Center the body on a clear background.')
    # A bilateral prior limits the influence of cast shadows on one flank.
    prior = np.minimum(axis-l,r-axis)
    prior = np.interp(np.arange(n),np.where(central)[0],prior[central])
    region = rgb[y0:y1]
    edge = np.pad(dist(region[:,2:],region[:,:-2]),((0,0),(1,1)))
    radius = np.arange(int(min(axis,w-axis)))
    li,ri = np.rint(axis).astype(int)-radius,np.rint(axis).astype(int)+radius
    paired = np.minimum(edge[:,li],42)+np.minimum(edge[:,ri],42)
    shared = edge_path(paired,prior)
    # Only track independent offsets near the joint contour.
    a = edge_path(edge[:,:mid],axis-shared)
    b = mid+edge_path(edge[:,mid:],axis+shared)
    support = np.minimum(edge[np.arange(n),a],edge[np.arange(n),b])
    drift = abs((a+b)/2-axis)
    uncertain = drift>max(1.5,.004*w)
    # Prefer the exterior flank if the other track turns inward onto a highlight.
    left_better = axis-a > b-axis
    b = np.where(uncertain & left_better,2*axis-a,b)
    a = np.where(uncertain & ~left_better,2*axis-b,a)
    valid = (b-a>10)&(drift<.027*w)&(support>=7)&(a>=margin)&(b<w-margin)
    agree = np.maximum(abs(l-a),abs(r-b))<.045*w
    gaps = np.flatnonzero(np.diff(np.r_[0,~valid,0])).reshape(-1,2)
    require(valid.mean()>=.68 and agree.mean()>=.65 and
            all(stop-start<=.18*n for start,stop in gaps),
            'Conflicting or missing flanks. Isolate the object or model the asymmetric part natively.')
    measured = valid & ~uncertain
    require(measured.mean()>.58,'Asymmetric or obscured contour. Reacquire a clean front view.')
    ids = np.flatnonzero(valid)
    width = np.interp(np.arange(n),ids,(b-a)[ids])
    center = np.interp(np.arange(n),ids,((a+b)*.5-axis)[ids])
    # Smooth only across adjacent scanlines. Preserve changes in section and
    # small observed axis wander rather than forcing perfect bilateral symmetry.
    def filt(x,k):
        return np.convolve(np.pad(x,k,mode='edge'),np.ones(2*k+1)/(2*k+1),mode='valid')
    # The visible ellipse at a lip or foot is foreshortening, not a bevel.
    cap = max(3,round(.032*n))
    rim = width[:cap].argmax()
    if rim and width[rim] > width[0]*1.035:
        width[:rim] = width[rim]
        measured[:rim] = False
    if width[-1]<.82*width[-cap]:
        width[-cap:] = width[-cap]
        measured[-cap:] = False
    center = filt(filt(center,max(3,n//36)),max(3,n//36))
    # Regularize curvature in pixel units. Reduce smoothing around sustained
    # changes of slope so that real ridges and shoulders can survive.
    k = max(2,n//80)
    rough = filt(width,k)
    curvature = abs(np.diff(rough,2,prepend=rough[0],append=rough[-1]))
    weight = (k**4)*.65/(1+(curvature/.35)**2)
    d = np.diff(np.eye(n),2,axis=0)
    trust = np.where(measured,1.,.35)
    width = np.linalg.solve(np.diag(trust)+d.T@(weight[1:-1,None]*d),trust*width)
    require(.12 < width.max()/n < 1.65 and width.min()>.035*n,
            'Insufficient wall clearance or unsupported proportions. Use native modeling.')
    return dict(size=[w,h],top=int(y0),bottom=int(y1),axis_px=float(axis),
                bilateral_fraction=float(measured.mean()),boundary_agreement=float(agree.mean()),
                unsupported_rows=(np.flatnonzero(~measured)+y0).tolist(),
                width_px=width.tolist(),center_offset_px=center.tolist())


def sections(views):
    n = min(240,min(len(v['width_px']) for v in views))
    z = np.linspace(0,1,n)
    def sample(v,key):
        m = len(v[key])
        return np.interp(z,np.linspace(0,1,m),v[key][::-1])/m
    x,y = views[0],views[-1]
    rx,ry = sample(x,'width_px')/2,sample(y,'width_px')/2
    require(np.max(abs(rx-ry)/np.maximum(rx,ry))<.38,
            'Side view differs too much. Check orientation, object identity and framing.')
    dx = sample(x,'center_offset_px')
    dy = sample(y,'center_offset_px') if len(views)>1 else np.zeros_like(dx)
    return np.stack((z,rx,ry,dx,dy),axis=1)


def run(image,side,height,out,dry=False,measure=False,diameter=None,recover=False):
    require(diameter is None or .001<=diameter<=10,'Invalid independent diameter in metres')
    files = [root_dir(p) for p in (image,side) if p is not None]
    out = root_dir(out)
    require(not out.exists(), 'Choose a fresh evidence directory')
    require(.02<=height<=5, 'Specify object height in metres, 0.02 to 5')
    start = time.perf_counter()
    identities = [digest(p) for p in files]
    require(len(set(identities))==len(files),'Supply an independent right view or omit --side')
    attempts, masks, views = [], {}, []
    try:
        for i,p in enumerate(files):
            rgb = load(p)
            try:
                views.append(observe(rgb))
            except ValueError as error:
                if not recover:
                    raise
                from .outline import retry
                entry = dict(view=i,original=str(error))
                attempts.append(entry)
                view,stats,masks[i] = retry(rgb)
                entry.update(stats)
                views.append(view)
        rings = sections(views)
    except ValueError as exc:
        result = dict(status='hold',next=str(exc),source_sha256=identities,executed_blender=False)
        result['attempts'] = attempts
        if not dry:
            out.mkdir(parents=True)
            write(out/'report.json',result)
        return 1,result
    require(identities==[digest(p) for p in files],'Input changed during observation')
    risks = []
    for i,v in enumerate(views):
        n = v['bottom']-v['top']
        mask = np.zeros(n,bool)
        mask[np.asarray(v['unsupported_rows'],dtype=int)-v['top']] = True
        for lo,hi in np.flatnonzero(np.diff(np.r_[0,mask,0])).reshape(-1,2):
            risks.append(dict(view=i,rows_from_top=[int(lo+v['top']),int(hi+v['top']-1)],
                              height_fraction=[round(1-hi/n,3),round(1-lo/n,3)],
                              reason='Inferred contour. Verify with a second angle before adding finish.'))
    risks.sort(key=lambda r:r['height_fraction'][0]-r['height_fraction'][1])
    result = dict(status='measured',height_m=height,source_sha256=identities,
                  inspect_first=risks[:3],
                  estimated_diameters_m=(2*height*rings[:,1:3].max(0)).round(6).tolist(),
                  bilateral_fraction=[round(v['bilateral_fraction'],3) for v in views],
                  section='elliptical' if side else 'circular depth assumed',
                  next='Inspect overlay at rim, shoulder and foot. Reject shadow or handle capture.',
                  visual_acceptance='unverified',executed_blender=False)
    result['attempts'] = attempts
    result['diameter_check'] = 'unverified'
    if diameter is not None:
        error = abs(float(2*height*rings[:,1:3].max())/diameter-1)
        result['diameter_check'] = dict(expected_m=diameter,relative_error=error,passed=error<=.05)
        if error>.05:
            result.update(status='hold',next='Diameter mismatch. Check perspective, cast shadows and units. Use a measured native section.')
    if dry:
        summary = result|dict(writes=0)
        return (1,summary) if result['status']=='hold' else summary
    out.mkdir(parents=True)
    for i,mask in masks.items():
        Image.fromarray(mask).save(out/f'retry-{i}.png')
    write(out/'observations.json',dict(views=views,rings=rings.tolist(),height_m=height))
    for i,(v,p) in enumerate(zip(views,files)):
        pixels = load(p).astype('uint8')
        for row,(d,c) in enumerate(zip(v['width_px'],v['center_offset_px'])):
            y = row+v['top']
            for x in (v['axis_px']+c-d/2,v['axis_px']+c+d/2):
                pixels[y,round(x)-1:round(x)+2] = (255,95,40) if y in v['unsupported_rows'] else (0,225,182)
        Image.fromarray(pixels).save(out/f'overlay-{i}.png')
    require(identities==[digest(p) for p in files],'Input changed before reconstruction')
    if not measure and result['status']!='hold':
        args = [blender(),'-b','--factory-startup','--disable-autoexec','-t','4',
                '--python-exit-code','1','-P',ROOT/'adapters'/'trace_native.py','--',out]
        for task in ('build','check'):
            try:
                log = invoke(args+[task],150)
            except Exception as error:
                write(out/'report.json',result|dict(status='failed',stage=task,error=str(error),
                      executed_blender=None,next='Keep the source. Do not adopt an unchecked derivative.'))
                raise
            (out/(task+'.log')).write_text(log,encoding='utf8')
        result.update(status='review',executed_blender=True,readback=read(out/'check.json'))
    result.update(seconds=round(time.perf_counter()-start,3),
                  hashes=hashes(out,[p.name for p in out.iterdir() if p.is_file()]))
    write(out/'report.json',result)
    summary = {k:v for k,v in result.items() if k!='hashes'}|dict(report=str(out/'report.json'))
    return (1,summary) if result['status']=='hold' else summary
