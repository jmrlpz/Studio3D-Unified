"""Studio3D • local 3D workshop. Exit 1 quality, 2 input, 3 capability, 4 budget, 5 internal."""
import argparse
import contextlib, json, sys
from pathlib import Path
from .base import (VERSION, ROOT, Quality, Missing, Exhausted, digest, doctor, guard,
                   read, require, root_dir, serial, write)

def flags():
    ap=argparse.ArgumentParser(prog='studio3d',description=__doc__)
    ap.add_argument('--version', action='version', version='Studio3D '+VERSION)
    command=ap.add_subparsers(dest='cmd',required=True)
    helptext=dict(surface='Author metric, localized PBR finish for a planar UV chart',assembly='Build and verify a bounded editable recessed assembly',adaptive='Plan and verify a small adaptive production workflow',identity='Report runtime identity, source digest and integrations',tech='Discover, validate, run or verify local technical operators',fit='Calibrate a selected mesh and material from registered turntable plates',assist='Plan with the shared skill registry. Pass route options after assist.',doctor='Probe tools, host and optional loopback model',init='Compile a brief and lock inputs',
        inspect='Read acceptance state and history',plan='Read the task graph',next='Issue a single-use packet',
        submit='Validate a response file',run='Execute selected worker mode',render='Build a fresh candidate',
        evaluate='Verify evidence and recompute mandatory gates',compare='Create matched sheets and amplified differences',
        resume='Recover an interrupted job',rollback='Check out an accepted revision',benchmark='Run acceptance or paired pilot',
        package='Pack best verified fixture',demo='Replay the arch, test rollback, package result',
        schemas='Export versioned JSON schemas',search='Find local procedures and verified fixes',register='Compare registered masks and landmarks',
        play='Serve selected GLB and client on loopback until interrupted',skills='Manage project-local skill copies',
        compose='Build a custom editable blockout from bounded scene JSON',
        recover='Inspect a local photo, stereo folder or moving shot and attempt a supported reconstruction',
        continuity='Localize transient flashes and transitions in short MP4 or MOV clips',
        finish='Diagnose registered highlight tracks or fit a reversible local material on a trusted scene',
        scene='Author a furnished tabletop from controlled text. Example: examples/lamplight.txt. See docs/SCENE.md',
        make='Build an editable product shot from turntable video with a lit camera move and optional registered material repair',
        outline='Recover a solid visual hull from centered level orthographic full-turn frames',
        trace='Measure an upright open vessel from plain-background photos and build an editable Blender shell',
        native='Inspect an existing Blender scene, optionally render or repair named mesh copies',
        study='Run the preregistered native lighting trial in separate operator stages',
        critique='Inspect an image, optional registered reference and consecutive frames',
        relight='Fit named native lights to a registered reference and preserve the best capture',
        calculate='List or apply unit-aware numerical operators',mcp='Serve read-only MCP tools over stdio',
        film='Render a six-second offline loop',patch='Verify an operator-reviewed patch in an isolated copy')
    for name,help_ in helptext.items():
        p=command.add_parser(name,description=help_,help=help_)
        p.add_argument('--json',action='store_true',help='compact machine-readable result')
        p.add_argument('--dry-run',action='store_true',help='describe invocation without writes or network')
        if name=='surface':
            p.add_argument('--spec', type=Path, required=True)
            p.add_argument('--out', type=Path, required=True)
            continue
        if name=='assembly':
            source=p.add_mutually_exclusive_group(required=True)
            source.add_argument('--brief', type=Path, help='bounded recessed-plate text brief')
            source.add_argument('--spec', type=Path, help='local metric assembly specification')
            p.add_argument('--out', type=Path, required=True, help='new derivative directory')
            p.add_argument('--mesh-only', action='store_true', help='skip preview rasterization')
            continue
        if name=='adaptive':
            p.add_argument('--brief', type=Path, required=True)
            p.add_argument('--out', type=Path, required=True)
            p.add_argument('--profile', type=Path)
            p.add_argument('--clip', type=Path)
            p.add_argument('--engine', choices=('auto','three','blender'), default='auto')
            p.add_argument('--apply-scoped', action='store_true', help='Build a separately verified correction candidate without replacing the original')
            continue
        if name=='tech':
            p.add_argument('action',choices=('brief','list','describe','validate','run','verify'))
            p.add_argument('operator',nargs='?',help='allowlisted operator ID from tech list')
            p.add_argument('--query',help='find applicable starting points by symptom (tech list or brief)')
            p.add_argument('--request',type=Path,help='local UTF-8 JSON request')
            p.add_argument('--out',type=Path,help='new derivative directory (existing directory for verify)')
            p.add_argument('--receipt',type=Path,help='optional new evidence receipt, or existing receipt for verify')
            p.add_argument('--native',action='store_true',help='opt-in Blender bake for dynamics only')
            continue
        p.add_argument('--project',type=Path,default=Path('projects/demo'))
        if name in ('doctor','run','benchmark','study','critique'):
            p.add_argument('--endpoint',help='explicit local HTTP /v1 origin')
            p.add_argument('--model')
            p.add_argument('--context',type=int,default=4096)
        if name=='recover':
            p.add_argument('--input',type=Path,required=True,help='Image, clip, rectified pair folder or calibrated plate folder containing capture.json. Use --dry-run for acquisition guidance.')
            p.add_argument('--track',nargs=3,action='append',metavar=('ID','X','Y'),help='Repeat for up to eight normalized first-frame centers. Builds timestamped Blender guides.')
            mode=p.add_mutually_exclusive_group()
            mode.add_argument('--color-center',action='store_true',help='Allow color centroid recovery only for distinct compact color targets with --track')
            mode.add_argument('--shape-center',action='store_true',help='Follow a rotating compact saturated silhouette center with --track. Split at cuts. Do not use for surface points.')
            p.add_argument('--opening-base-z',type=float,help='Fit a pointed arch with measured world floor Z in metres. Pair folder needs landmarks.json with registered spring_left, spring_right and crown pixels.')
            p.add_argument('--anchor',type=float,nargs=2,metavar=('X','Y'),help='Track a point in a short clip, normalized top-left origin')
            p.add_argument('--out',type=Path,required=True)
            p.add_argument('--measure',action='store_true',help='Skip Blender, preserve evidence')
            p.add_argument('--flat-mm',type=float,nargs=2,metavar=('WIDTH','THICKNESS'),help='Single frontal photograph of a planar part only')
        if name=='continuity':
            p.add_argument('--clip',type=Path,required=True)
            p.add_argument('--out',type=Path,required=True)
            p.add_argument('--basic',action='store_true',help='omit optional OpenCV flow compensation')
        if name=='finish':
            p.add_argument('--reuse',action='store_true',help='verify and reuse complete matching local evidence without rendering')
            p.add_argument('--request',type=Path,required=True,help='Finish.v1 JSON with numbered PNG plates')
            p.add_argument('--out',type=Path,required=True)
        if name=='scene':
            p.add_argument('--brief',type=Path,required=True,help='UTF-8. First line: study dusk low focus tea seed 17. Next: tea cup center')
            p.add_argument('--out',type=Path,required=True,help='New project folder')
            p.add_argument('--condition',choices=('new','handled'),default='new')
            p.add_argument('--variation',type=float,default=1.,help='Material and silhouette variation 0..1')
            p.add_argument('--grain-mm',type=float,default=4.2,help='Timber growth spacing 1..12 mm')
            p.add_argument('--quick',action='store_true',help='512 px comparison and six motion frames')
            p.add_argument('--no-correct',action='store_true',help='Keep planned lights without fitting')
        if name=='make':
            p.add_argument('--input',type=Path,required=True,help='8..48 even frames, centered orthographic full turn MP4/MOV')
            p.add_argument('--height-m',type=float,required=True)
            p.add_argument('--style',choices=['plinth','dial'],default='plinth')
            p.add_argument('--capture',type=Path,help='Reuse a matching trusted outline video measurement folder')
            p.add_argument('--plates',type=Path,help='registered PNGs and mask-N.png for frames 1,3,5,8')
            p.add_argument('--out',type=Path,required=True)
        if name=='outline':
            capture=p.add_mutually_exclusive_group(required=True)
            capture.add_argument('--video',type=Path,help='8..48 frame centered level MP4/MOV, one full revolution')
            capture.add_argument('--views',type=Path,nargs='+',help='equal positive viewing azimuth steps, no duplicate endpoint')
            p.add_argument('--height-m',type=float,required=True)
            p.add_argument('--measure',action='store_true')
            p.add_argument('--out',type=Path,required=True)
        if name=='trace':
            p.add_argument('--retry',action='store_true',help='on contour failure test a stable foreground mask')
            p.add_argument('--image',type=Path,required=True,help='centered front photograph')
            p.add_argument('--side',type=Path,help='optional right photograph at 90 degrees')
            p.add_argument('--height-m',type=float,required=True,help='known or explicitly assumed height in metres')
            p.add_argument('--check-diameter-m',type=float,help='hold on over 5%% error against an independent maximum diameter')
            p.add_argument('--measure',action='store_true',help='write observations only, without Blender')
            p.add_argument('--out',type=Path,required=True)
        if name=='fit':
            for key in ('request','out'):p.add_argument('--'+key,type=Path,required=True)
        if name=='init':
            p.add_argument('--brief',default='Repair the Meridian arch joint')
            for key in ('config','limits','reference'):p.add_argument('--'+key,type=Path)
        if name in ('next','submit'):
            if name=='next':p.add_argument('--context',type=int,default=4096)
            else:
                for key in ('task-id','base','response'):p.add_argument('--'+key,required=True)
        if name=='run':
            p.add_argument('--mode',choices=['files','local','replay'],default='files')
            p.add_argument('--vision',action='store_true',help='probe then send only the joint crop')
        if name=='rollback':p.add_argument('--to',default='base')
        if name=='resume':p.add_argument('--limits',type=Path,help='explicit budget adjustment')
        if name in ('benchmark','package','schemas','register','film','patch'):p.add_argument('--out',type=Path,required=True)
        if name=='benchmark':
            p.add_argument('--calculators',action='store_true',help='paired B can issue one typed calculation per attempt')
            p.add_argument('--bind',action='store_true',help='bind measured operands by name for paired calculators')
            p.add_argument('--suite',choices=['all','arch','physics','film','browser','visual','resilience','paired','portable','knowledge'],default='all')
            p.add_argument('--seed',type=int,default=141)
            p.add_argument('--arm',choices=['local','files','score'],default='files')
            p.add_argument('--answers',type=Path)
        if name=='search':p.add_argument('query')
        if name=='calculate':p.add_argument('--request',type=Path)
        if name=='study':
            p.add_argument('stage',choices=['prepare','files','local','score','judge'])
            p.add_argument('--out',type=Path,required=True)
            p.add_argument('--assets',type=Path)
            p.add_argument('--case',choices=['WaterBottle','BarramundiFish','Lantern','SheenChair'],help='Run one fixture instead of all four')
        if name in ('critique','relight'):
            p.add_argument('--reference',type=Path,required=name=='relight')
            p.add_argument('--mask',type=Path)
        if name=='critique':
            p.add_argument('--image',type=Path,required=True)
            p.add_argument('--reference-mask',type=Path)
            p.add_argument('--frames',nargs='+',type=Path,default=[])
        if name=='relight':
            p.add_argument('--blend',type=Path,required=True)
            p.add_argument('--cameras',nargs='+',required=True)
            p.add_argument('--control',type=Path)
            p.add_argument('--lights',nargs='+',required=True)
            p.add_argument('--out',type=Path,required=True)
            p.add_argument('--steps',type=int,default=3)
            p.add_argument('--select',help='Restore an accepted index or best, without rendering')
            p.add_argument('--samples',type=int,default=32)
        if name=='native':
            p.add_argument('--blend',type=Path,required=True)
            p.add_argument('--out',type=Path,required=True)
            p.add_argument('--objects',nargs='+',default=[])
            p.add_argument('--support')
            p.add_argument('--fix',choices=['orient','seat'])
            p.add_argument('--cameras',nargs='+',default=[])
            p.add_argument('--width',type=int,default=960)
            p.add_argument('--samples',type=int,default=32)
        if name=='compose':
            p.add_argument('--spec',required=True,type=Path)
            p.add_argument('--edit',type=Path)
            p.add_argument('--out',required=True,type=Path)
        if name=='skills':p.add_argument('action',choices=['install','remove','verify'])
        if name=='patch':p.add_argument('--diff',type=Path,required=True)
        if name=='register':
            for key in ['reference','mask','landmarks']:p.add_argument('--'+key,type=Path,required=True)
    return ap

def worker(a):
    from .worker import Worker
    return Worker(a.endpoint,a.model,a.context)

def demo(root):
    from .project import Project,initialise
    root=root_dir(root)
    if not (root/'history.db').exists():initialise(root)
    p=Project(root)
    try:
        result=p.replay()
        if result['metrics']['failures']:raise Quality(str(result['metrics']['failures']))
        best=result['best']
        damaged=p.rollback('base')['metrics']
        fixed=p.rollback('best')['metrics']
        p.compare()
        name=root/('Meridian-'+best+'.zip')
        pkg=p.package(name) if not name.exists() else dict(archive=str(name),sha256=digest(name))
        return dict(mode='replay',before_m=damaged['gap_m'],after_m=fixed['gap_m'],
            tests=fixed['tests'],profiles=fixed['profile_iou'],rollback=p.s['current']==best,
            evidence=str(root/'comparison'/best),revision=best,package=pkg)
    finally:p.close()

def execute(a):
    if a.cmd=='surface':
        from .surface_chart import run
        return run(a.spec, a.out, dry_run=a.dry_run)
    k=a.cmd
    if k=='assembly':
        from .assembly import execute as assembly_execute
        return assembly_execute(a)
    if k=='adaptive':
        from .adaptive import execute as adaptive_execute
        return adaptive_execute(a)
    if k=='identity':
        from .runtime import identity
        return identity()
    if k=='continuity':
        from .continuity import run
        return run(a)
    if k=='scene':
        from .scene import run
        return run(a)
    if k=='make':
        from .make import run
        return run(a)
    if k=='finish':
        from .finish import run
        return run(a)
    if k=='recover':
        from .recover import run
        return run(a.input,a.out,a.dry_run,a.measure,flat=a.flat_mm,anchor=a.anchor,tracks=a.track,chroma=a.color_center,shape=a.shape_center,base_z=a.opening_base_z)
    if k=='outline':
        from .outline import run
        return run(a)
    if k=='trace':
        from .trace import run
        return run(a.image,a.side,a.height_m,a.out,a.dry_run,a.measure,a.check_diameter_m,a.retry)
    if k=='tech':
        from .tech_registry import dispatch
        return dispatch(a.action,a.operator,request=a.request,out=a.out,receipt=a.receipt,
                        native=a.native,dry_run=a.dry_run,query=a.query)
    from .project import Project,initialise,render
    from .contracts import SCHEMAS,validate
    from .worker import operate
    if a.dry_run and k=='fit':
        from .fit import plan as fit_plan
        return fit_plan(read(a.request))
    if a.dry_run:return dict(command=k,project=str(a.project),dry_run=True,writes=0)
    if k=='fit':
        from .fit import run
        return run(a.request,a.out)
    if k=='doctor':
        result=doctor()
        if a.endpoint:result['endpoint']=worker(a).probe()
        if not all(result['tools'].values()) or not result['build']:return 3,result
        return result
    if k=='init':return initialise(a.project,a.brief,read(a.config) if a.config else None,
        read(a.limits) if a.limits else None,a.reference)
    if k=='schemas':
        require(not a.out.exists(),'Choose new schema folder')
        for name,d in SCHEMAS.items():write(a.out/(name+'.v1.json'),{'$schema':'https://json-schema.org/draft/2020-12/schema',**d})
        return dict(names=list(SCHEMAS))
    if k=='calculate':
        from .calculations import catalog,calculate
        return calculate(read(a.request)) if a.request else catalog()
    if k=='study':
        from . import studies
        root=root_dir(a.out)
        if a.stage=='prepare':
            studies.stage_all(root,a.assets or ROOT/'examples/study-assets',a.case)
            return studies.proxies(root,a.case)
        if a.stage in ('files','local'):
            return studies.solicit(root,worker(a) if a.stage=='local' else None,a.case)
        if a.stage=='score':return studies.score(root,a.case)
        return studies.judge(root,worker(a) if a.endpoint else None,a.case)
    if k=='critique':
        from .imaging import critique
        result=critique(a.image,a.mask,a.reference,a.reference_mask,a.frames)
        if a.endpoint:
            from .worker import photo
            from PIL import Image
            with Image.open(a.image) as im:
                result['unverified_opinion']=worker(a).ask('As a visual critic, list two visible defects, pixel locations and competing explanations as JSON. State uncertainty.',photo(im))
        return result
    if k=='relight':
        from .relight import relight
        return relight(a)
    if k=='native':
        from .native import audit
        return audit(a)
    if k=='compose':
        from .workshop import compose
        return compose(a.spec,a.edit,a.out)
    if k=='search':
        from .skills import route
        cases=[]
        if (a.project/'history.db').is_file():
            p=Project(a.project)
            try:cases=p.cases(a.query)
            finally:p.close()
        result = dict(skills=route(a.query),cases=cases)
        if any(term in a.query.lower() for term in ('silhouette','contour','flut','turntable','oval','vase','low contrast','trace')):
            import shutil
            from .base import blender
            result['recovery'] = dict(
                photo='trace --retry --image FRONT --side RIGHT --height-m H --measure --out NEW',
                solid='outline --views FRAME... --height-m H --out NEW (level centered full turn)',
                clip='python -m studio3d.turntable --retry --clip FILE --height-m H --out NEW'
                     if all(shutil.which(k) for k in ('ffmpeg','ffprobe')) else 'Supply equal-step frames or install FFmpeg with ffprobe.',
                native=shutil.which(blender()) or 'Use --measure or set STUDIO3D_BLENDER',
                dependencies='Core Pillow and NumPy. No OpenCV needed.')
        return result
    if k=='register':
        from .reference import registered
        require(not a.out.exists(),'Choose new folder')
        return registered(a.reference.resolve().parent,read(a.reference),a.mask,read(a.landmarks),a.out)
    if k=='skills':
        from .skills import manage
        return manage(a.project,a.action)
    if k=='benchmark':
        from .benchmark import benchmark
        return benchmark(a)
    if k=='patch':
        from .skills import review_patch
        return review_patch(a.diff,a.out)
    if k=='demo':return demo(a.project)
    p=Project(a.project)
    try:
        if k=='plan':return p.graph()
        if k=='inspect':return dict(contract=p.c,graph=p.graph(),history=p.history())
        if k=='next':return p.packet(a.context)
        if k=='submit':
            f=Path(a.response)
            require(f.is_file() and f.stat().st_size<=8192,'Use a response file <=8KiB')
            return p.submit(a.task_id,a.base,f.read_text(encoding='utf-8-sig'))
        if k=='render':return p.build(True)
        if k=='resume':
            if a.limits:
                updated=p.s['limits']|read(a.limits)
                validate('Project',p.c|dict(limits=updated))
                p.log('budget',updated)
                p.s['limits']=updated
                p.save()
            if p.s['pending'] or not p.s['current']:return p.build()
            if p.s['working']:
                p.log('interrupted',p.s['working']);p.s['working']=None;p.save()
            return p.graph()
        if k=='run':
            if a.mode=='replay':res=p.replay()
            elif a.mode=='local':
                w=worker(a)
                if a.vision and not w.probe()['tests']['image']:raise Missing('Image probe failed, use text')
                res=operate(p,w,a.vision)
            else:
                if p.s['pending'] or not p.s['current']:return p.build()
                if p.graph()['next']=='repair':return p.packet()
                res=p.graph()
            return (1 if res['metrics']['failures'] else 0),res
        if k=='rollback':return p.rollback(a.to)
        if k=='package':return p.package(a.out)
        if k=='compare':return p.compare()
        p.version()
        if k=='film':
            from .film import produce
            guard(p.p,p.s['limits'],p.s['used'])
            return produce(a.out,p.folder(p.s['current'])/'gate.glb')
        if k=='play':
            from .skills import serve
            return serve(p.folder(p.s['current'])/'gate.glb')
        if k=='evaluate':
            p.version('base')
            require(p.s['engine']==render.fingerprint(),'Rebaseline required')
            m=render.evaluate(p.folder(p.s['current']),p.folder('base'),p.c['tolerance_m'])
            return (1 if m['failures'] else 0),m
    finally:p.close()

def main():
    if len(sys.argv)>1 and sys.argv[1]=="assist":
        import subprocess
        return subprocess.call([sys.executable,"-B",str(ROOT/"pdev.py"),"route",*sys.argv[2:]])
    a=flags().parse_args()
    if a.cmd=='mcp' and not a.dry_run:
        from .mcp import listen
        return listen()
    try:
        if a.dry_run or getattr(a,'reuse',False) or a.cmd in ('surface','identity','tech','play','search','schemas','calculate','inspect','plan'):
            lane=contextlib.nullcontext()
        elif a.cmd=='recover' and a.measure:
            from .measure_resources import measurement_lane
            lane=measurement_lane(a.input,a.out)
        else:lane=serial()
        with lane:
            result=execute(a)
        status,result=result if isinstance(result,tuple) else (0,result)
    except KeyboardInterrupt:return 130
    except Exception as e:
        status=next((i for t,i in [(Quality,1),((ValueError,FileNotFoundError,KeyError,TypeError,FileExistsError),2),
            (Missing,3),(Exhausted,4)] if isinstance(e,t)),5)
        result=dict(error=str(e)[:1400],exit=status)
        if status==4 and getattr(a,'project',None) and a.cmd!='tech' and (a.project/'history.db').exists():
            result.update(restart='studio3d resume --project "'+str(a.project)+'" --limits limits.json')
            with contextlib.suppress(Exception):
                from .project import Project
                p=Project(a.project)
                result.update(best=p.s['best'],used=p.s['used'],failures=p.graph()['metrics'].get('failures',[]))
                p.close()
    print(json.dumps(result,allow_nan=False,indent=None if a.json else 2))
    return status
if __name__=='__main__':sys.exit(main())
