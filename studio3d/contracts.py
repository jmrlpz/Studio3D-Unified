"""Canonical schemas. Export an interoperable copy with studio3d schemas."""
from jsonschema import Draft202012Validator
from .base import encode, require

def obj(**fields):
    return dict(type="object",properties=fields,required=list(fields),additionalProperties=False)
def schema(**kw):return obj(schema_version={"const":1},**kw)
def array(items,n=0):return dict(type="array",items=items,minItems=n)
def vec(a,b,n=3):return dict(array(dict(type='number',minimum=a,maximum=b),n),maxItems=n)
def enum(*choices):return dict(enum=list(choices))
def exact(s):return dict(const=s)
def num(lo,hi):return dict(type='number',minimum=lo,maximum=hi)

S=dict(type='string',minLength=1,maxLength=2000)
N=dict(type='number')
I=dict(type='integer',minimum=0)
B=dict(type='boolean')
H=dict(type='string',pattern='^[a-f0-9]{64}$')
ID=dict(type='string',pattern='^[a-zA-Z0-9_-]{1,70}$')
E=array(S,1)
METRES=exact('m')
LIMITS=obj(attempts=I,seconds=num(0,864000),tokens=I,reserve_mib=I,vram_free_mib=I,paid_usd=exact(0))
CFG=obj(seed=I,radius_m=num(1.2,1.85),spring_m=num(2,2.65),gap_m=num(-.15,.15),
        camera=vec(-30,30),lens_mm=num(25,65),cycles=B)
ACTION=obj(operation=exact('set_transform'),asset_id=exact('landing'),space=exact('world'),
           delta_m=dict(type='array',prefixItems=[exact(0),exact(0),num(-.1,.1)],minItems=3,maxItems=3),
           prediction=dict(S,maxLength=240),verify=exact(['landing_gap','walk_route','profile_views']))
SCHEMAS={
'Project':schema(id=ID,units=METRES,brief=S,hard=E,preferences=array(S),uncertainties=array(S),
        exclusions=array(S),delivery=E,config=CFG,limits=LIMITS,tolerance_m=num(.00001,.005),
        targets=obj(hz=N,p95_ms=N,over25_per_120=I),assets=array(ID,1),reference_ids=array(ID)),
'Reference':schema(id=ID,path=S,sha256=H,projection=enum('perspective','orthographic','unknown'),
        registration=enum('locked','ambiguous'),units=enum('m','px'),protected=array(S),
        landmarks=dict(type='object',additionalProperties=vec(0,1,2)),unseen=S),
'Camera':schema(id=ID,units=METRES,eye=vec(-1000,1000),look=vec(-1000,1000),lens_mm=num(1,2000),
        width=I,height=I,frame=I,seed=I,renderer=S,transform=S,exposure=N,quality=S),
'Asset':schema(id=ID,source=S,author=S,license=S,redistribution=enum('allowed','restricted','unknown'),sha256=H),
'Task':schema(task_id=ID,base_revision=ID,goal=S,constraints=E,evidence=E,allowed_actions=E,
        acceptance=S,depends_on=array(ID),cost_seconds=N,scope=E),
'Action':ACTION,
'Capture':schema(camera_id=ID,revision=ID,pass_id=ID,path=S,sha256=H),
'Measurement':schema(name=ID,value=N,units=enum('m','mm','px','ms','ratio','s'),evidence=E,noise=N),
'Defect':schema(id=ID,priority=I,causes=E,test=S,evidence=E),
'Decision':schema(revision=ID,parent=ID,disposition=enum('baseline','accepted','rejected','rollback'),
    reason=S,mode=enum('files','local','replay','preset','operator'),evidence=E),
'Checkpoint':schema(best=ID,revision=ID,contract=H,hashes=dict(type='object',minProperties=1,additionalProperties=H)),
'ToolManifest':schema(package=S,url=S,revision=S,integrity=S,license=S,attribution=S,requires=S,
    permissions=S,role=S,smoke=S),
'Review':schema(id=ID,revision=ID,reviewer=S,kind=enum('self','independent','pending'),evidence=E,
    verdict=enum('pass','fail','pending'),notes=S),
'Release':schema(project=ID,revision=ID,asset_ids=array(ID,1),evidence=E,version=S,rebuild=S)
}
BLOCK=obj(id=dict(type='string',pattern='^[a-z][a-z0-9_]{0,40}$'),shape=enum('box','sphere','cylinder','cone','ring'),
    center_m=vec(-100,100),size_m=vec(.01,100),rotation_deg=vec(-360,360),bevel_m=num(0,1),
    color=vec(0,1),roughness=num(.01,1),metallic=num(0,1),glow=num(0,8))
SCHEMAS['Scene']=schema(units=METRES,eye_m=vec(-150,150),look_m=vec(-100,100),alternate_m=vec(-150,150),
    key_m=vec(-100,100),lens_mm=num(18,120),sky=vec(0,1),selected_1080=B,
    objects=dict(array(BLOCK,1),maxItems=80),protect=array(ID),
    contacts=dict(array(obj(above=ID,below=ID,tolerance_m=num(.00001,.02))),maxItems=80))
SCHEMAS['Edit']=schema(base_sha256=H,asset_id=ID,operation=exact('translate'),delta_m=vec(-5,5))

FIT=dict(type='object',additionalProperties=False,required=['source','object','cameras','width','samples'],
    properties=dict(source=S,object=S,cameras=dict(array(S,2),maxItems=4,uniqueItems=True),
        width=dict(type='integer',minimum=160,maximum=1024),samples=dict(type='integer',minimum=1,maximum=64),
        references=dict(array(S,2),maxItems=4,uniqueItems=True),region=vec(0,1,2),
        controls=dict(type='object',maxProperties=2,additionalProperties=S),
        **{k+'_steps':dict(type='integer',minimum=0,maximum=4) for k in ['profile','roughness','frequency']}))
SCHEMAS['Fit']=FIT

def validate(kind,data):
    encode(data)
    err=next(Draft202012Validator(SCHEMAS[kind]).iter_errors(data),None)
    if err:
        where='.'.join(map(str,err.path)) or kind
        raise ValueError(where+' '+err.message[:160])
    return data

def record(schema_name,**fields):return validate(schema_name,dict(schema_version=1,**fields))

def migrate_project(p):
    p=dict(p)
    if p.get('schema_version')==0:
        require(p.pop('units',None)=='mm','Expected millimetres for v0')
        p.update(schema_version=1,units='m',tolerance_m=p.pop('tolerance_mm')/1000)
    return validate('Project',p)
