"""Local graph, immutable candidates and a transactional selection pointer."""
import re, sqlite3, uuid
from .base import *
from .contracts import record,validate,migrate_project
from . import render
LIMITS=dict(attempts=12,seconds=900,tokens=24000,reserve_mib=1024,vram_free_mib=0,paid_usd=0)
def uid():return uuid.uuid4().hex
def new_contract(brief,options=None,limits=None):
    groups={'hard':[],'preferences':[],'uncertainties':[],'exclusions':[],'delivery':[]}
    for line in re.split(r'[\n;]+',brief):
        line=line.strip()
        if not line: continue
        group=next((g for pattern,g in [(r'avoid|never|exclude|do not','exclusions'),
         (r'prefer|ideally|style','preferences'),(r'must|lock|preserve|require','hard'),
         (r'export|deliver','delivery')] if re.search(pattern,line,re.I)),'uncertainties')
        groups[group].append(line)
    groups['hard']+=['fixed camera, profile and exit','no new failed gate']
    groups['delivery']+=['editable blend','GLB','matched captures','tested browser route']
    config=read(ROOT/'fixtures/arch/input.json')
    if options: config.update(options)
    return record('Project',id=uid(),units='m',brief=brief,config=config,limits=LIMITS|(limits or {}),
       assets=['gate'],reference_ids=[],tolerance_m=.001,
       targets=dict(hz=60,p95_ms=20,over25_per_120=2),**groups)

def initialise(p,brief='Repair the Meridian arch joint',options=None,limits=None,reference=None):
    p=root_dir(p)
    require(not p.exists() or not any(p.iterdir()),'Use a new or empty project')
    contract=new_contract(brief,options,limits)
    p.mkdir(parents=True,exist_ok=True)
    locked={}
    if reference:
        # Private media stays here. A single input has no implicit registration or depth.
        from PIL import Image
        with Image.open(reference) as im:
            require(im.width*im.height<=24000000,'Reference too large')
            im.verify()
        atomic(p/'inputs/art.bin',Path(reference).read_bytes())
        contract['reference_ids'].append('art')
        ref=record('Reference',id='art',path='inputs/art.bin',sha256=digest(p/'inputs/art.bin'),
            projection='unknown',registration='ambiguous',units='px',protected=[],landmarks={},
            unseen='Inferred only. Supply registered masks and labeled landmarks to score.')
        write(p/'inputs/reference.json',ref)
        locked=hashes(p,['inputs/art.bin','inputs/reference.json'])
    write(p/'contract.json',contract)
    asset=record('Asset',id='gate',source='adapters/arch.py',author='Studio3D original generator',
        license='original project output',redistribution='allowed',sha256=digest(ROOT/'adapters/arch.py'))
    write(p/'assets.json',[asset])
    locked.update(hashes(p,['contract.json','assets.json']))
    db=sqlite3.connect(p/'history.db')
    with db:
        db.executescript("""
        PRAGMA user_version=1;
        CREATE TABLE state(data TEXT NOT NULL);
        CREATE TABLE versions(id TEXT PRIMARY KEY, parent TEXT, accepted INTEGER, cache TEXT, data TEXT);
        CREATE TABLE events(seq INTEGER PRIMARY KEY, utc TEXT DEFAULT CURRENT_TIMESTAMP, kind TEXT, data TEXT);
        CREATE VIRTUAL TABLE cases USING fts5(symptom,context,cause,correction,checks,limits,revision,version);
        """)
        db.execute('INSERT INTO state VALUES(?)',(encode(dict(locked=locked,best=None,current=None,
            task=None,pending=None,malformed=0,failures=0,used=dict(attempts=0,tokens=0,seconds=0),
            limits=contract['limits'],engine=None,working=None)),))
    db.close()
    return contract

def solve(measured,strategy=0):
    # Search the signed residual. Try coarse millimetres before 0.1 mm adjustment.
    if strategy==0:
        step=.005
        d=min((i*step for i in range(-20,21)),key=lambda x:abs(measured+x))
        d=min((d+i*.0001 for i in range(-25,26)),key=lambda x:abs(measured+x))
    elif strategy==1:d=round(-measured,5)
    else:d=-measured
    d=min(.1,max(-.1,round(d,7)))
    return dict(operation='set_transform',asset_id='landing',space='world',delta_m=[0,0,d],
        prediction='Cancel signed joint residual in metres',verify=['landing_gap','walk_route','profile_views'])

def decide(best,m):
    added=set(m['failures'])-set(best['failures'])
    if added:return False,'new failure '+','.join(sorted(added))
    if len(m['failures'])<len(best['failures']):return True,'fewer blockers'
    if abs(m['gap_m'])+1e-6<abs(best['gap_m']):return True,'improved beyond 1 micrometre floor'
    return False,'no significant improvement'

class Project:
    def __init__(self,p):
        self.p=root_dir(p)
        db=path(self.p,'history.db')
        require(db.is_file(),'Run init first')
        self.db=sqlite3.connect(db,timeout=2)
        try:self._load()
        except BaseException:
            self.db.close()
            raise

    def _load(self):
        require(self.db.execute('PRAGMA user_version').fetchone()[0]==1,'Unsupported database version')
        self.db.execute('PRAGMA trusted_schema=OFF')
        self.s=parse(self.db.execute('SELECT data FROM state').fetchone()[0])
        verify(self.p,self.s['locked'])
        self.c=migrate_project(read(self.p/'contract.json'))

    def close(self):self.db.close()
    def log(self,kind,data):
        self.db.execute('INSERT INTO events(kind,data) VALUES(?,?)',(kind,encode(data)))
    def save(self):
        self.db.execute('UPDATE state SET data=?',(encode(self.s),))
        self.db.commit()
    def folder(self,v):return path(self.p,'candidates/'+v)
    def version(self,v=None,check=True):
        v=v or self.s['current']
        row=self.db.execute('SELECT data FROM versions WHERE id=?',(v,)).fetchone()
        require(row,'Unknown revision')
        data=parse(row[0])
        if check:
            require(set(render.FILES+['metrics.json','records.json'])<=set(data['hashes']),'Incomplete evidence')
            verify(self.folder(v),data['hashes'])
        return data

    def history(self):
        return [dict(seq=i,utc=t,kind=k,**parse(d)) for i,t,k,d in self.db.execute('SELECT * FROM events ORDER BY seq')]
    def cases(self,q):
        words=re.findall(r'[A-Za-z0-9]+',q)[:8]
        if not words:return []
        return list(self.db.execute('SELECT * FROM cases WHERE cases MATCH ? AND version=? ORDER BY rank LIMIT 3',
            (' OR '.join('"'+x+'"' for x in words),VERSION)))
    def graph(self):
        s=self.s
        m=self.version()['metrics'] if s['current'] else {}
        step=('capture' if not m else 'review' if not m['failures'] else
              'blocked' if s['failures']>=9 or set(m['failures'])-{'landing_gap'} else
              'execute' if s['pending'] else 'repair')
        return dict(next=step,current=s['current'],best=s['best'],interrupt=s['working'],metrics=m,
          budget=s['limits'],used=s['used'],strategy=s['failures']//3,
          jobs=[dict(id=k,depends_on=deps,success=t) for k,deps,t in [
          ('capture',[],'locked baseline'),('repair',['capture'],'valid reply'),
          ('execute',['repair'],'joint and protected checks'),('review',['execute'],'inspect contact sheets'),
          ('package',['review'],'verified allowlist')]])

    def begin(self,op):
        s=self.s
        guard(self.p,s['limits'],s['used'])
        if s['working']:self.log('interrupted',s['working'])
        s['working']=dict(op=op,started=time.time())
        if op=='build':s['used']['attempts']+=1
        self.save()
    def finish(self):
        s=self.s
        if s['working']:
            s['used']['seconds']+=max(0,time.time()-s['working']['started'])
            s['working']=None
        self.save()
    def packet(self,context=4096):
        s=self.s
        require(self.graph()['next']=='repair','No open repair. Inspect plan.')
        guard(self.p,s['limits'],s['used'])
        if not s['task']:s['task']='t-'+uid()
        v=s['current']
        data=self.version()
        m=data['metrics']
        ev=['candidates/'+v+'/'+name for name in ['geometry.json','joint-beauty.png','hero-profile.png']]
        task=record('Task',task_id=s['task'],base_revision=v,goal='Seat landing flush with both neighbours',
          constraints=self.c['hard'],evidence=ev,allowed_actions=['set_transform'],
          acceptance='absolute signed joint error <= '+str(self.c['tolerance_m'])+' m',
          depends_on=['capture'],cost_seconds=20,scope=['landing'])
        from .skills import route
        task.update(brief=self.c['brief'][:240],observation=dict(signed_gap_m=m['gap_m'],
          sign='landing top minus approach top, Z up',exit_joint_m=m['joints_m'][1],
          profile_iou=m['profile_iou'],visibility='joint close-up',previous=s.get('last')),
          procedures=route('architecture','landing',limit=2),cases=self.cases('landing'),
          response_only=solve(0),instructions='Return only the response object. Replace delta_m[2] with a signed number in [-0.1,0.1] and predict the result. Keep all other fields fixed.')
        if s['failures']>=3:task['strategy']=['','Check the glTF Y-up residual against Blender Z-up.','Compute displacement from both measured surfaces independently.'][s['failures']//3]
        if s['malformed']>=2:
            task['choices']=[solve(m['gap_m'],1),solve(-m['gap_m'],1)]
            task['instructions']='Return exactly {"choice":0} or {"choice":1}.'
        for k in ('cases','procedures','brief'):
            if len(encode(task))>min(6800,(context-400)*3):task.pop(k,None)
        require(len(encode(task))<=max(1,(context-300)*3),'Context too small')
        write(self.p/'task.json',task)
        self.save()
        return task

    def submit(self,task_id,base,reply,mode='files'):
        s=self.s
        require(task_id and s['task']==task_id and s['current']==base and not s['pending'],'Stale or consumed task')
        self.version()
        try:
            response=parse(reply)
            if s['malformed']>=2:
                require(isinstance(response,dict) and set(response)=={'choice'} and type(response['choice']) is int
                        and response['choice'] in (0,1),'Choose 0 or 1')
                gap=self.version()['metrics']['gap_m']
                response=solve(gap if response['choice']==0 else -gap,1)
                mode='preset'
            validate('Action',response)
            self.apply(response)
        except (ValueError,TypeError) as e:
            s['malformed']+=1
            self.log('invalid',dict(task_id=task_id,count=s['malformed'],mode=mode))
            if s['malformed']==2:self.log('fallback',dict(method='finite choices'))
            self.save()
            raise ValueError(str(e)[:180]) from None
        s.update(task=None,pending=dict(mode=mode,response=response,task_id=task_id,base_revision=base),malformed=0)
        self.log('submitted',s['pending'])
        self.save()
        return s['pending']

    def apply(self,action):
        validate('Action',action)
        cfg=self.version()['config'].copy()
        cfg['gap_m']=round(cfg['gap_m']+action['delta_m'][2],7)
        require(abs(cfg['gap_m'])<=.15,'Would exceed fixture envelope')
        return cfg

    def build(self,fresh=False):
        s=self.s
        parent=s['current']
        if parent and not s['pending'] and not fresh:return self.graph()
        if parent:
            self.version('base')
            self.version(s['best'])
        pending=s['pending']
        if pending:require(pending['base_revision']==parent,'Stale operation')
        cfg=self.apply(pending['response']) if pending else (self.version()['config'] if parent else self.c['config'])
        engine=render.fingerprint()
        require(not s['engine'] or s['engine']==engine,'Renderer or metric changed. Rebaseline in a new project.')
        cache=stamp([cfg,engine,s['locked']])
        self.begin('build')
        try:
            v='r-'+uid()[:10] if parent else 'base'
            out=self.folder(v)
            if out.exists():
                require(not parent,'Duplicate candidate')
                out.rename(self.folder('interrupted-'+uid()))
            cached=False
            if not fresh:
                for (old,) in self.db.execute('SELECT id FROM versions WHERE cache=?',(cache,)):
                    try:prior=self.version(old)
                    except ValueError:
                        self.log('corrupt-cache',dict(revision=old))
                        continue
                    out.mkdir()
                    for k in prior['hashes']:
                        if k not in ('metrics.json','records.json'):shutil.copyfile(path(self.folder(old),k),path(out,k))
                    files=hashes(out,[k for k in prior['hashes'] if k not in ('metrics.json','records.json')])
                    cached=True
                    break
            if not cached:
                files=render.build(out,cfg,not parent,min(180,s['limits']['seconds']-s['used']['seconds']))
            m=render.evaluate(out,self.folder('base'),self.c['tolerance_m'])
            write(out/'metrics.json',m)
            ok,reason=decide(self.version(s['best'])['metrics'],m) if parent else (True,'initial capture')
            disposition=('accepted' if ok else 'rejected') if parent else 'baseline'
            mode=pending['mode'] if pending else 'operator'
            evidence=['candidates/'+v+'/'+x for x in ('metrics.json','browser.json','joint-beauty.png')]
            d=record('Decision',revision=v,parent=parent or v,disposition=disposition,reason=reason,
                mode=mode,evidence=evidence)
            records=[record('Measurement',name='landing_gap',value=m['gap_m'],units='m',noise=1e-6,evidence=evidence),
                record('Camera',id='hero',units='m',eye=cfg['camera'],look=[0,0,2],lens_mm=cfg['lens_mm'],
                  width=960,height=540,frame=0,seed=cfg['seed'],renderer='Three WebGL2',transform='ACESFilmic',
                  exposure=1.16,quality='preview AA PCF 1536'),
                record('Review',id='art',revision=v,reviewer='unassigned',kind='pending',evidence=evidence,
                  verdict='pending',notes='Inspect at delivery size and close range.')]
            # Diagnostic cameras use the glTF basis. Store them in the same Blender basis as hero.
            for ident,eye,look,fov,w,h in [
                ('side',[-7.8,-7.8,3.1],[0,0,2],31,960,540),
                ('joint',[.045,-1.295,.055],[0,-.992,.001],18,960,540),
                ('walk',[0,.1,1.57+cfg['gap_m']],[0,3.1,1.99+cfg['gap_m']],None,720,420)]:
                lens=(36*h/w)/(2*math.tan(math.radians(fov/2))) if fov else cfg['lens_mm']*(720/420)/(960/540)
                records.append(record('Camera',id=ident,units='m',eye=eye,look=look,lens_mm=lens,
                    width=w,height=h,frame=0,seed=cfg['seed'],renderer='Three WebGL2',transform='ACESFilmic',
                    exposure=1.16,quality='shadowless diagnostic' if ident=='joint' else 'preview AA PCF 1536'))
            if m['failures']:records.append(record('Defect',id=m['failures'][0],priority=0,
               causes=['surface offset','basis conversion'],test='measure Blender and imported top bounds',evidence=evidence))
            for name in render.PASSES:
                records.append(record('Capture',revision=v,camera_id=name.split('-')[0] if '-' in name else ('hero' if name=='repeat' else 'walk'),
                    pass_id=name,path='candidates/'+v+'/'+name+'.png',sha256=files[name+'.png']))
            write(out/'records.json',records)
            files.update(hashes(out,['metrics.json','records.json']))
            verify(out,files)
            data=dict(config=cfg,hashes=files,metrics=m,decision=d,cache_hit=cached)
            self.db.execute('INSERT INTO versions VALUES(?,?,?,?,?)',(v,parent,ok,cache,encode(data)))
            if ok:
                s.update(best=v,current=v,failures=0)
                if parent and not m['failures'] and pending:
                    self.db.execute('INSERT INTO cases VALUES(?,?,?,?,?,?,?,?)',('landing gap','Blender m Z-up to GLB',
                      'vertical offset',encode(pending['response']['delta_m']),'both joints, profile, route',
                      'rigid slabs only; check intended steps',parent+' -> '+v,VERSION))
            elif pending:
                s['failures']+=1
                if s['failures'] in (3,6,9):self.log('strategy',dict(failures=s['failures'],
                    change={3:'compare engine bases',6:'derive both surface offsets',9:'blocked'}[s['failures']]))
            s.update(engine=engine,task=None,pending=None,last=dict(reason=reason,gap_m=m['gap_m'],failures=m['failures']))
            self.log('decision',d)
            if ok:self.log('checkpoint',record('Checkpoint',best=v,revision=v,contract=s['locked']['contract.json'],hashes=files))
            self.finish()
            return dict(revision=v,disposition=disposition,metrics=m,cache_hit=cached,selected=s['best'])
        except BaseException:
            self.db.rollback()
            self.s=parse(self.db.execute('SELECT data FROM state').fetchone()[0])
            self.finish()
            raise

    def rollback(self,v):
        if v=='best':v=self.s['best']
        data=self.version(v)
        require(data['decision']['disposition']!='rejected','Unaccepted revision')
        self.log('rollback',record('Decision',revision=v,parent=self.s['current'],disposition='rollback',
           mode='operator',reason='explicit checkout, retain best',evidence=data['decision']['evidence']))
        self.s.update(current=v,task=None,pending=None,malformed=0)
        self.save()
        return self.graph()

    def replay(self):
        if not self.s['current'] or self.s['pending']:self.build()
        while self.graph()['next']=='repair':
            t=self.packet()
            action=solve(self.version()['metrics']['gap_m'],self.s['failures']//3)
            if self.s['malformed']>=2:action={'choice':0}
            self.submit(t['task_id'],t['base_revision'],encode(action),'replay')
            self.build()
            if self.s['best']!=self.s['current']:self.rollback('best')
        return self.graph()

    def compare(self):
        self.version('base')
        self.version()
        return render.compare(self.folder('base'),self.folder(self.s['current']),path(self.p,'comparison/'+self.s['current']))

    def package(self,dest):
        v=self.s['best']
        data=self.version(v)
        if data['metrics']['failures']:raise Quality('Unresolved mandatory fixture gates')
        require(not self.c['reference_ids'],'Ambiguous reference needs registration and review before release')
        assets=read(self.p/'assets.json')
        require(assets and [validate('Asset',a)['id'] for a in assets]==self.c['assets']
            and all(a['redistribution']=='allowed' and a['sha256']==digest(path(ROOT,a['source'])) for a in assets),
            'Unverified asset rights or source mismatch')
        require(render.fingerprint()==self.s['engine'],'Rebaseline changed tools')
        release=record('Release',project=self.c['id'],revision=v,asset_ids=self.c['assets'],
            version=VERSION,rebuild='Use Studio3D 1.0.0 with input.json as init --config, then render.',
            evidence=['metrics.json','browser.json','validation.json'])
        write(self.p/'release.json',release)
        files={k:path(self.folder(v),k) for k in data['hashes']}
        files.update({k:path(self.p,k) for k in ('assets.json','release.json')})
        files['README.md']=ROOT/'docs/PROJECT.md'
        files.update({k:path(ROOT,k) for k in ('adapters/arch.py','web/app.ts','web/index.html','web/viewer.cjs',
            'web/tsconfig.json','package.json','package-lock.json')})
        return archive(dest,files)
