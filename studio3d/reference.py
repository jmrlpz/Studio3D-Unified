from .render import *
from .contracts import validate
from PIL import ImageDraw

def registered(p,entry,mask,marks,out):
    validate('Reference',entry)
    require(entry['registration']=='locked' and entry['projection']!='unknown','Ambiguous registration')
    target=path(p,entry['path'])
    verify(p,{entry['path']:entry['sha256']})
    require(entry['landmarks'] and set(entry['landmarks'])==set(marks),'Missing protected landmark')
    with Image.open(target) as im:
        w,h=im.size
        bb=im.convert('L').point(lambda v:255 if v>=128 else 0).getbbox()
        require(bb,'Empty target')
        diag=math.hypot(bb[2]-bb[0],bb[3]-bb[1])
        with Image.open(mask) as candidate:
            require(im.size==candidate.size,'Different registration')
            overlay=Image.merge('RGB',(im.convert('L'),candidate.convert('L'),candidate.convert('L')))
    draw=ImageDraw.Draw(overlay)
    errors={}
    for k,(x,y) in entry['landmarks'].items():
        a,b=marks[k]
        require(all(type(t) in (int,float) and 0<=t<=1 for t in [a,b]),'Normalized coordinates required')
        dx,dy=(a-x)*w,(b-y)*h
        errors[k]=dict(dx_px=dx,dy_px=dy,relative=math.hypot(dx,dy)/diag)
        draw.line((x*w,y*h,a*w,b*h),fill='orange',width=3)
        draw.ellipse((a*w-3,b*h-3,a*w+3,b*h+3),fill='magenta')
    out.mkdir(parents=True,exist_ok=True)
    overlay.save(out/'overlay.png')
    result=dict(iou=mask_iou(target,mask),landmarks=errors,
        max_relative=max(v['relative'] for v in errors.values()),diagonal_px=diag)
    write(out/'registration.json',result)
    return result

def visual(p):
    from .contracts import record
    p.mkdir(parents=True,exist_ok=False)
    invoke(['node','web/runner.ts',p,'fixtures'])
    d=read(p/'observations.json')
    e=d['emblem']
    keys=['ear','beak','pupil','nose','left','right']
    marks=lambda v:{k:[x/640,y/480] for k,(x,y) in zip(keys,e[v]['marks'])}
    ref=record('Reference',id='owl',path='target-mask.png',sha256=digest(p/'target-mask.png'),
       registration='locked',projection='orthographic',units='px',protected=keys,
       landmarks=marks('target'),unseen='oblique validation only')
    write(p/'reference.json',ref)
    def measure(label,name):
        r=registered(p,ref,p/(name+'-mask.png'),marks(label),p/label)
        row=e[label]
        return dict(**r,orientation=row['sign'],volume=row['depth'],parallax_px=row['parallax'],
            passed=r['iou']>=.98 and r['max_relative']<=.01 and row['sign']==e['target']['sign']
               and row['depth']>1 and abs(row['parallax'])>10)
    before=measure('failed','offset')
    after=measure('fixed','fixed')
    m=d['materials']
    pairs={k:pixels(p/('known-'+k+'.png'),p/('repaired-'+k+'.png')) for k in ('broad','rake')}
    tests=dict(emblem=not before['passed'] and before['iou']<.98 and before['max_relative']>.01
           and before['orientation']!=after['orientation'] and after['passed'],
        channels=m['bad']['metal']!=239 and m['bad']['rough']!=56 and m['fixed']==m['known']
           and m['fixed']['metal']==239 and m['fixed']['rough']==56 and m['fixed']['linear'],
        finite=not m['bad']['finite'] and m['fixed']['finite'],
        lights=all(x['mae']<.01 for x in pairs.values()) and
            pixels(p/'swapped-broad.png',p/'repaired-broad.png',p/'difference')['mae']>1,
        console=not d['errors'])
    pixels(p/'offset.png',p/'fixed.png',p/'identity')
    report=dict(tests=tests,before=before,after=after,materials=m,pairs=pairs,artistic_review='pending')
    write(p/'visual.json',report)
    if not all(tests.values()):raise Quality(str(tests))
    return report
