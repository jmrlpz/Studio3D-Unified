"""Acceptance drills. Use a fresh output root for each run."""
from .project import *
from .worker import Worker
from . import film, reference

def knowledge(out):
    def checks(x):
        return dict(extinction=all(abs(t-math.exp(-x['density']*z))<.001 for z,t in x['rays']),
            roots=max(map(abs,x['root_error_m']))<=.002,
            exposure=max(x['gray'])<1 and abs(sum(x['gray'])/len(x['gray'])-.18)<.02,
            pose=all(lo<=a<=hi for lo,a,hi in x['limits']),
            weights=min(x['weights'])>=0 and abs(sum(x['weights'])-1)<1e-5,
            slide=max(math.dist(p,x['feet'][0]) for p in x['feet'])<.005,
            advection=x['speed']*x['dt']/x['dx']<=1,
            continuity=all(b-a==1 for a,b in zip(x['frames'],x['frames'][1:])),
            boundary=sum(d for d,solid in x['cells'] if solid)<1e-6)
    clean=dict(density=.1,rays=[[1,.90484],[4,.67032]],root_error_m=[.001,-.001],gray=[.17,.19],
        limits=[[-60,20,60]],weights=[.25,.75],feet=[[0,0,0],[.001,0,0]],speed=1.,dt=.02,dx=.04,
        frames=[11,12,13],cells=[[.7,False],[0,True]])
    dirty=clean|dict(rays=clean['rays'][::-1][:1]+[[1,.31]],root_error_m=[.12],gray=[.1,1],
        limits=[[-60,90,60]],weights=[.91,.2],feet=[[0,0,0],[.08,0,0]],speed=4.,
        frames=[11,12,14],cells=[[.3,True]])
    good,bad=checks(clean),checks(dirty)
    write(out/'knowledge.json',dict(clean=clean,damaged=dirty,good=good,bad=bad))
    if not all(good.values()) or any(bad.values()):raise Quality('Analytic controls failed')
    return good

def benchmark(a):
    out=root_dir(a.out)
    require(not out.exists(),'Choose new output folder')
    out.mkdir(parents=True)
    if a.suite=='paired':
        from .pilot import pilot
        return pilot(a,out)
    return acceptance(a,out)

def check(tests):
    if not all(tests.values()):raise Quality('Failed '+' '.join(k for k,v in tests.items() if not v))
    return tests

def rejected(error,fn):
    try:fn()
    except error:return True
    return False

def portable(out):
    root=out/'File worker trial'
    initialise(root,options=dict(gap_m=-.017,cycles=False))
    p=Project(root)
    try:
        p.build()
        packet=p.packet()
        reply=dict(operation='set_transform',asset_id='landing',space='world',
            delta_m=[0,0,.017],prediction='Both joints will be level',verify=['landing_gap','walk_route','profile_views'])
        write(root/'reply.json',reply)
        issue=lambda text:p.submit(packet['task_id'],packet['base_revision'],text)
        bad=rejected(ValueError,lambda:issue('{"bogus":true}'))
        accepted=issue((root/'reply.json').read_text())
        stale=rejected(ValueError,lambda:issue(encode(reply)))
        p.close()
        p=Project(root)
        p.build()
        data=p.version()
        pkg=p.package(root/'derivative.zip')
        dest=out/'Clean extraction'
        with zipfile.ZipFile(pkg['archive']) as z:
            for n in z.namelist():path(dest,n)
            z.extractall(dest)
        verify(dest,{line[66:]:line[:64] for line in (dest/'SHA256SUMS.txt').read_text().splitlines()})
        invoke(['node','web/runner.ts',dest,'verify'])
        checks=check(dict(files=data['decision']['mode']=='files' and not data['metrics']['failures'],
          invalid=bad,stale=stale,extraction=all(read(dest/'browser.json')['assertions'].values()),
          origin='files'==accepted['mode']))
        write(out/'portable.json',dict(tests=checks,sha256=pkg['sha256'],model='hand-authored external response',
            signed_gap_before=-.017,signed_gap_after=data['metrics']['gap_m']))
        return checks
    finally:p.close()

def resilience(out):
    import socket
    folder=out/'Recovery trial'
    initialise(folder,options=dict(gap_m=.023,cycles=False))
    p=Project(folder)
    tests={}
    try:
        p.build()
        base=p.version()
        t=p.packet()
        action=solve(-.005)
        def propose():p.submit(t['task_id'],t['base_revision'],encode(action))
        propose()
        tests['stale']=rejected(ValueError,propose)
        p.begin('build')
        p.close()
        p=Project(folder)
        tests['interrupt']=p.s['working']['op']=='build' and p.s['pending']['task_id']==t['task_id']
        failed=p.build()
        tests['rejected']=failed['disposition']=='rejected' and p.version()==base
        # Damage only a disposable rejected cache entry.
        atomic(p.folder(failed['revision'])/'gate.glb',b'corrupt')
        t=p.packet();propose()
        again=p.build()
        tests['cache']=not again['cache_hit'] and any(x['kind']=='corrupt-cache' for x in p.history())
        t=p.packet();propose()
        cached=p.build()
        tests['strategy']=cached['cache_hit'] and p.graph()['strategy']==1
        t=p.packet()
        tests['bad_replies']=all(rejected(ValueError,lambda:p.submit(t['task_id'],t['base_revision'],'{}')) for _ in range(2))
        tests['choices']=len(p.packet()['choices'])==2
        with socket.socket() as s:
            s.bind(('127.0.0.1',0))
            worker=Worker('http://127.0.0.1:'+str(s.getsockname()[1]),'fixture',timeout=2)
            tests['disconnect']=rejected(Missing,lambda:worker.ask('test'))
        tests['disk']=rejected(Exhausted,lambda:guard(folder,LIMITS|dict(reserve_mib=10**9),p.s['used']))
        tests['memory']=rejected((Exhausted,Missing),lambda:guard(folder,LIMITS|dict(vram_free_mib=10**9),p.s['used']))
        tests['preserved']=p.version()==base
        p.submit(t['task_id'],t['base_revision'],'{"choice":0}')
        fixed=p.build()
        tests['fallback']=p.version()['decision']['mode']=='preset' and fixed['metrics']['gap_m']==0
        tests['best']=p.rollback('base')['best']==fixed['revision'] and p.rollback('best')['current']==fixed['revision']
        write(out/'resilience.json',dict(tests=tests,events=[e for e in p.history() if e['kind']!='checkpoint']))
        return check(tests)
    finally:p.close()

def acceptance(a,out):
    from .__main__ import demo
    t=time.monotonic()
    def wanted(*names):return a.suite=='all' or a.suite in names
    report=dict(schema_version=1,command='studio3d benchmark --suite '+a.suite+' --out FRESH_FOLDER',
        environment=doctor(),checks={},failures={},elapsed_s={},paid_usd=0)
    def run(name,fn):
        start=time.monotonic()
        try:report['checks'][name]=fn()
        except (ValueError,KeyError,RuntimeError,OSError,Quality,Missing,Exhausted) as e:
            report['failures'][name]=dict(error=str(e)[:500],type=type(e).__name__)
        report['elapsed_s'][name]=round(time.monotonic()-start,3)
        write(out/'report.json',report)
    guard(out,LIMITS,dict(seconds=0,attempts=0,tokens=0))
    if wanted('arch','browser','film'):
        root=out/'arch'
        def arch():
            result=demo(root)
            result.pop('evidence')
            result['package'].pop('archive')
            check(dict(raised=abs(result['before_m']-.012)<1e-6,
                flush=abs(result['after_m'])<=.001,rollback=result['rollback'],**result['tests']))
            return result
        run('arch',arch)
        if 'arch' in report['checks']:
            gate=root/'candidates'/report['checks']['arch']['revision']
            if wanted('browser'):
                def browser():
                    negative=read(root/'candidates/base/negative.json')
                    test=read(gate/'browser.json')
                    shutil.copyfile(gate/'gate.glb',out/'gate.glb')
                    invoke(['node','web/runner.ts',out,'timing'],100)
                    times=read(out/'timing.json')
                    hardware=not any(n in times['gpu'].lower() for n in ['swiftshader','llvmpipe','software'])
                    checks=check(dict(**test['assertions'],console=not test['errors'],stuck=not negative['stuck']['lit'],
                        broken=not negative['broken']['ready'] and bool(negative['broken']['error']),
                        timing=len(times['runs'])==3 and not times['errors']))
                    checks['timing_summary']=[{k:v for k,v in row.items() if k!='ms'} for row in times['runs']]
                    checks['hardware']=hardware
                    checks['target_met']=hardware and all(r['p95']<=20 and r['over25']<=2 for r in times['runs'])
                    return checks
                run('browser',browser)
            if wanted('film'):run('film',lambda:film.produce(out/'film',gate/'gate.glb'))
    if wanted('visual'):run('visual',lambda:reference.visual(out/'visual'))
    if wanted('physics'):
        def physics():
            invoke(['node','web/drop.ts',out],25)
            data=read(out/'drop.json')
            return dict(tests=check(data['tests']),step=data['good']['first'],ccd_min=data['on']['lowest'])
        run('physics',physics)
    if wanted('knowledge'):run('knowledge',lambda:knowledge(out))
    if wanted('resilience'):run('resilience',lambda:resilience(out))
    if wanted('portable'):run('portable',lambda:portable(out))
    report['total_seconds']=round(time.monotonic()-t,3)
    report['hashes']=hashes(out,[p.relative_to(out).as_posix() for p in out.rglob('*') if p.is_file()
        and p.name!='report.json' and p.suffix not in ('.db','.pcm')])
    write(out/'report.json',report)
    code=1 if report['failures'] else 0
    if code:
        kinds={r['type'] for r in report['failures'].values()}
        if 'Missing' in kinds:code=3
        elif 'Exhausted' in kinds:code=4
    return code,dict(passed=list(report['checks']),failures=report['failures'],seconds=report['total_seconds'],report=str(out/'report.json'))
