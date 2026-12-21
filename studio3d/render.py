"""Blender and Three measurements use evaluated vertices and world-space bounds."""
from .base import *
from PIL import Image,ImageChops,ImageDraw,ImageStat

PASSES=['hero-'+p for p in ('beauty','profile','normal','depth','wire')]+['side-profile','side-beauty','joint-beauty','walk','repeat']
FILES=['input.json','geometry.json','browser.json','validation.json','gate.glb','gate.blend']+[p+'.png' for p in PASSES]

def fingerprint():
    names=['adapters/arch.py','web/index.html','web/runner.ts','.build/app.js','package-lock.json',
           'studio3d/render.py','requirements.lock']
    if not (ROOT/'.build/app.js').exists():raise Missing('Run npm run build first')
    return stamp(hashes(ROOT,names))

def build(folder,config,negative=False,limit=150):
    folder.mkdir(parents=True,exist_ok=False)
    write(folder/'input.json',config)
    start=time.monotonic()
    invoke([blender(),'-b','--factory-startup','--disable-autoexec','--python-exit-code','1',
            '--python','adapters/arch.py','--',folder],limit)
    invoke(['node','web/runner.ts',folder,'negative' if negative else 'verify'],max(.01,limit-time.monotonic()+start))
    return hashes(folder,FILES+(['cycles.png'] if config['cycles'] else [])+(['negative.json'] if negative else []))

def pixels(a,b,output=None):
    with Image.open(a) as aa, Image.open(b) as bb:
        require(aa.size==bb.size,'Registration size mismatch')
        a,b=aa.convert('RGB'),bb.convert('RGB')
    delta=ImageChops.difference(a,b)
    stats=ImageStat.Stat(delta)
    if output:
        w,h=a.size
        sheet=Image.new('RGB',(w*2,h+32),'#102731')
        edit=ImageDraw.Draw(sheet)
        for i,(im,title) in enumerate([(a,'BASELINE'),(b,'CANDIDATE')]):
            sheet.paste(im,(w*i,32))
            edit.text((w*i+10,8),title,fill='#c7f6ed',font_size=15)
        sheet.save(output.with_suffix('.png'))
        delta.point(lambda x:min(255,x*4)).save(output.with_name(output.name+'-diff.png'))
    return dict(mae=sum(stats.mean)/3,rmse=(sum(v*v for v in stats.rms)/3)**.5,
        max_delta=max(x[1] for x in stats.extrema))

def mask_iou(a,b):
    with Image.open(a) as x,Image.open(b) as y:
        require(x.size==y.size,'Mask size mismatch')
        x,y=[im.convert('L').point(lambda v:255 if v>=128 else 0) for im in (x,y)]
        union=ImageChops.lighter(x,y).histogram()[255]
        require(union>0,'Empty mask')
        return ImageChops.darker(x,y).histogram()[255]/union

def evaluate(folder,ref,tol):
    geo=read(folder/'geometry.json')
    bounds=geo['bounds']
    web=read(folder/'browser.json')
    base=read(ref/'browser.json')
    slabs=web['slabs']
    gaps=[bounds['landing'][1][2]-bounds[n][1][2] for n in ('approach','exit')]
    parity=max(abs(slabs[i]['max']['y']-bounds[n][1][2]) for i,n in enumerate(('approach','landing','exit')))
    profile={v:mask_iou(ref/(v+'-profile.png'),folder/(v+'-profile.png')) for v in ('hero','side')}
    noise=pixels(ref/'hero-beauty.png',ref/'repeat.png')
    delta={v:pixels(ref/(v+'-beauty.png'),folder/(v+'-beauty.png')) for v in ('hero','side','joint')}
    tests={'landing_gap':max(map(abs,gaps))<=tol,'parity':parity<1e-5,
       'profile':profile==dict(hero=1.,side=1.) and base['profile']==web['profile'],
       'mesh':not geo['invalid'] and geo['faces']>0,
       'glb':not read(folder/'validation.json')['issues']['numErrors'],
       'console':not web['errors'],'settings':all(base[k]==web[k] for k in ('revision','gpu','browser'))
           and geo['version']==read(ref/'geometry.json')['version'],
       'control':delta['side']['mae']<=.8+noise['mae'],**web['assertions']}
    return dict(gap_m=gaps[0],joints_m=gaps,parity_m=parity,profile_iou=profile,noise=noise,delta=delta,
        tests=tests,failures=[k for k,v in tests.items() if not v],faces=geo['faces'])

def compare(old,new,out):
    out.mkdir(parents=True,exist_ok=True)
    report={}
    for view in ['hero-beauty','joint-beauty','side-beauty','cycles']:
        if (old/(view+'.png')).exists() and (new/(view+'.png')).exists():
            report[view]=pixels(old/(view+'.png'),new/(view+'.png'),out/view)
    write(out/'metrics.json',report)
    return report
