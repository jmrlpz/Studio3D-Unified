"""Rebuild one editable five-operator ceramic bench. Only first-party bundled inputs."""
import argparse
import math
from pathlib import Path
import shutil
from statistics import median
import sys
import time

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from studio3d.base import blender,digest,invoke,parse,read,require,root_dir,write


def compare(folder):
    from PIL import Image,ImageChops,ImageDraw,ImageStat
    w,h=256,192; pad=14; gap=12
    board=Image.new('RGB',(2*w+2*pad+gap,2*h+2*pad+85),(25,29,29))
    draw=ImageDraw.Draw(board);stats={}
    draw.text((pad,10),'CERAMIC RELIEF BENCH  /  MATCHED NATIVE CAPTURES',fill=(237,235,219))
    for i,label in enumerate(['wide','detail']):
        y=50+i*(h+35)
        before=Image.open(folder/f'before-{label}.png').convert('RGB')
        after=Image.open(folder/f'after-{label}.png').convert('RGB')
        require(before.size==after.size==(w,h),'Unexpected native capture size')
        d=ImageChops.difference(before,after);bbox=d.getbbox()
        require(bbox is not None,'Identical before/after capture: '+label)
        stats[label]=dict(size=[w,h],different_pixels=sum(any(p) for p in zip(*[iter(d.tobytes())]*3)),
                          mean_abs_rgb_8bit=ImageStat.Stat(d).mean)
        for j,(name,img) in enumerate([('BASELINE',before),('INTEGRATED',after)]):
            x=pad+j*(w+gap)
            draw.text((x,y-16),f'{name}  /  {label}  /  frame {31 if label=="wide" else 1}',
                      fill=(191,202,194))
            board.paste(img,(x,y))
    board.save(folder/'comparison.png')
    samples=read(folder/'gauge-samples.json')
    require(len(samples)>=6,'Too few visible fixed native scale marks')
    def gauge(image):
        im=Image.open(image).convert('L')
        def val(pt):
            u,v=pt;x,y=math.floor(u),math.floor(v);a,b=u-x,v-y
            return sum(im.getpixel((x+i,y+j))*wx*wy for i,wx in enumerate((1-a,a)) for j,wy in enumerate((1-b,b)))
        marks=[]
        for row in samples:
            vals=[]
            for t in row:
                flank1,dark,flank2=map(val,t);bright=.5*(flank1+flank2)
                vals.append((bright-dark)/max(1,bright+dark))
            marks.append(median(vals))
        return median(marks)
    original=gauge(folder/'focus-before-control.png');corrected=gauge(folder/'after-detail.png')
    stats['focus_only']=dict(marks=len(samples),baseline_median_display_contrast=original,
                             corrected_median_display_contrast=corrected,
                             description='Matched final scene and fixed gauge; only native DOF settings changed.')
    require(corrected>original,'Fixed-gauge contrast did not improve in the isolated focus comparison')
    return stats


def run(out, *, support_demo=False):
    out=root_dir(out)
    require(out.parent.is_dir() and not out.exists(),'Choose a new output directory under an existing parent')
    require(shutil.disk_usage(out.parent).free>256*(1<<20),'Keep at least 256 MiB disk free')
    require(not any(p==out or p.is_relative_to(out) for p in (ROOT,ROOT/'examples')),'Choose a separate output directory')
    out.mkdir()
    costs={};runs={};receipts={}
    def cmd(tag,args,limit=120):
        t=time.perf_counter()
        output=invoke(args,limit,cwd=ROOT)
        costs[tag]=round(time.perf_counter()-t,3)
        return output
    def native(stage):
        output=cmd('native_'+stage,[blender(),'-b','--factory-startup','--disable-autoexec','-t','2',
                   '--python-exit-code','1','--python',Path(__file__).with_name('native_scene.py'),
                   '--',stage,out],240 if stage=='capture' else 120)
        (out/(stage+'.log')).write_text(output,encoding='utf-8')
    def cli(tag,args):
        return parse(cmd(tag,[sys.executable,'-B','-m','studio3d','tech',*args,'--json']))
    if support_demo:
        native('support-demo');native('support-reopen')
        source=ROOT/'examples/tech_integrated/evidence/rejected-01/baseline.blend'
        report=dict(status='passed',source_sha256=digest(source),derivative_sha256=digest(out/'supported-scene.blend'),
                    support=read(out/'support-check.json'),reopened=read(out/'native-support-reopen.json'),seconds=costs)
        write(out/'support-demo-report.json',report)
        return report
    inventory=cli('inventory',['list'])
    require(all(r['availability']=='present_unprobed' for r in inventory['operators']),
            'Install the five candidate lanes in the same checkout first; see tech list')
    def operator(name,packet,expected,fileop=False):
        receipt=out/(name+'.receipt.json');flags=['--request',packet]
        if fileop:flags+=['--out',out/name]
        cli('validate_'+name,['validate',name,'--request',packet])
        report=cli('run_'+name,['run',name,*flags,'--receipt',receipt])
        require(report['result']['status']==expected, f'{name} held or rejected; inspect {receipt}')
        verify=cli('verify_'+name,['verify',name,*flags,'--receipt',receipt])
        require(verify['status']=='integrity_matched','Receipt did not verify: '+name)
        runs[name]=dict(decision=report['result']['status'],result_sha256=report['result_sha256'],
                        verified_files=verify['artifacts_verified'])
        receipts[name]=digest(receipt)
    mp=ROOT/'examples/tech_materials/request.json';op=ROOT/'examples/tech_optics/native-request.json'
    g_source=ROOT/'examples/tech_geometry/panel.blend';g_packet=ROOT/'examples/tech_geometry/request.json'
    d_packet=ROOT/'examples/tech_dynamics/lift.json'
    native('author')
    baseline=digest(out/'baseline.blend')
    geo=read(g_packet);geo['source']='baseline.blend';write(out/'geometry.json',geo)
    env=dict(schema_version=1,source_blend='geometry/candidate.blend',terrain='Terrace soil',
             prototype='Leaf master',collection='Grounded plants',settings=dict(seed=7421,count=85,attempt_budget=1800,
             bounds_xy_m=[-1.50,-1.0,1.50,1.02],basal_vertices=[0,1,2,3],max_slope_deg=22,min_spacing_m=.175,
             max_gap_m=.002,scale_range=[.70,1.16],exclusions_xy_m=[[-.59,.03,.91,.45]],baseline_z_m=-.52))
    write(out/'environment.json',env)
    motion=read(d_packet)
    for track in ('platform_m','camera_m'):
        base=motion['keys'][0][track][:]
        for records in ('keys','holdout'):
            for row in motion[records]:
                row[track]=[round(b+.35*(v-b),10) for b,v in zip(base,row[track])]
    motion['holdout_tolerance_m']*=.35
    write(out/'motion.json',motion)
    operator('geometry',out/'geometry.json','accepted',True)
    operator('environment',out/'environment.json','complete',True)
    operator('materials',mp,'accepted');operator('optics',op,'recommended')
    operator('dynamics',out/'motion.json','pass',True)
    native('support');native('support-reopen');native('apply');native('inspect');native('capture')
    pixels=compare(out)
    require(baseline==digest(out/'baseline.blend'),'Authored baseline was changed')
    require(read(out/'geometry.receipt.json')['result']['source_sha256']==baseline,'Geometry operated on another source')
    require(read(out/'environment.receipt.json')['result']['source_sha256']==digest(out/'geometry'/'candidate.blend'),
            'Environment did not consume the accepted geometry derivative')
    support=read(out/'support-check.json')
    require(support['source_sha256']==digest(out/'environment'/'scene.blend') and
            support['derivative_sha256']==digest(out/'supported-scene.blend'),'Support derivative provenance mismatch')
    files=['baseline.blend','geometry/candidate.blend','environment/scene.blend','supported-scene.blend',
           'support-check.json','native-support-reopen.json','Ceramic-relief-bench.blend',
           'before-wide.png','after-wide.png','before-detail.png','after-detail.png','focus-before-control.png',
           'gauge-samples.json','comparison.png','reopen.json']
    report=dict(status='passed',source='first-party synthetic modular fixture',operators=runs,receipts=receipts,
                input_sha256={str(p.relative_to(ROOT)).replace('\\','/'):digest(p) for p in (g_source,g_packet,mp,op,d_packet)},
                artifact_sha256={n:digest(out/n) for n in files},native=read(out/'reopen.json'),pixels=pixels,seconds=costs,
                limits=['No new scene-specific optical or material estimation: transferred from calibrated synthetic packets.',
                        'A/B pixels establish changed renders, not artistic preference, physical truth or production photorealism.'])
    write(out/'integrated-report.json',report)
    return report


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--out',required=True,type=Path)
    ap.add_argument('--support-demo',action='store_true',help='Reopen the actual first failed bench, diagnose and repair or hold')
    args=ap.parse_args();report=run(args.out,support_demo=args.support_demo)
    print('Native graded-bed repair/holds passed: support-demo-report.json' if args.support_demo else
          'Integrated five-lane native reopen passed; see integrated-report.json and comparison.png.')
