"""Bounded subprocesses, project-local paths, content hashes and reproducible archives."""
import contextlib, ctypes, hashlib, json, math, ntpath, os, platform, shutil, subprocess
import sys, tempfile, threading, time, zipfile
from pathlib import Path, PureWindowsPath
from . import VERSION

ROOT = Path(__file__).resolve().parents[1]
class Quality(Exception): pass
class Missing(Exception): pass
class Exhausted(Exception): pass

def require(ok, reason):
    if not ok:
        raise ValueError(reason)

def path(root, key):
    p=Path(key)
    require(str(key) and not (p.is_absolute() or PureWindowsPath(key).drive or ':' in str(key)
            or '\\' in str(key) or '..' in p.parts or '.'==str(key)), 'Unsafe relative path')
    q=root
    for name in p.parts:
        q=q/name
        require(not q.is_symlink() and not q.is_junction() and not name.endswith((' ','.'))
                and not ntpath.isreserved(name), 'Unsafe file component')
    require(q.resolve().is_relative_to(root.resolve()), 'Outside project')
    return q

def root_dir(p):
    p=Path(p).absolute()
    require(not any(x.is_symlink() or x.is_junction() for x in [p,*p.parents]), 'Linked root')
    return p.resolve()

def digest(p):
    with p.open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()

def encode(obj):
    return json.dumps(obj,ensure_ascii=True,allow_nan=False,sort_keys=True,separators=(',',':'))

def stamp(obj): return hashlib.sha256(encode(obj).encode()).hexdigest()

def parse(txt):
    def pairs(ls):
        require(len(dict(ls))==len(ls),'Duplicate keys')
        return dict(ls)
    obj=json.loads(txt,object_pairs_hook=pairs)
    encode(obj)
    return obj

def read(p):
    require(p.stat().st_size<=8_000_000,'Oversized JSON')
    return parse(p.read_text(encoding='utf-8-sig'))

def atomic(p,data):
    p.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=p.parent,delete=False) as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    os.replace(f.name,p)

def write(p,obj): atomic(p,(json.dumps(obj,allow_nan=False,indent=2)+'\n').encode())

def hashes(folder,names):
    return {n:digest(path(folder,n)) for n in sorted(set(names))}

def verify(folder,manifest):
    for n,h in manifest.items():
        p=path(folder,n)
        require(p.is_file() and p.stat().st_size and digest(p)==h,'Missing or changed evidence '+n)

def archive(dest,files):
    require(not dest.exists(),'Choose a new archive name')
    dest.parent.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(dest,'x',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        sums=[]
        for name,p in sorted(files.items()):
            require('..' not in Path(name).parts and not PureWindowsPath(name).drive and
                not name.startswith(('/','\\')) and ':' not in name and '\\' not in name,'Unsafe ZIP member')
            require(not p.is_symlink() and p.is_file() and not any(
                part.lower().startswith(('.env','.git','.ssh','credentials','secrets')) or
                part in ('node_modules','__pycache__') for part in Path(name).parts)
                and p.suffix.lower() not in ('.pem','.key','.pfx','.p12','.gguf'), 'Restricted member')
            data=p.read_bytes()
            sums.append(hashlib.sha256(data).hexdigest()+'  '+name)
            z.writestr(zipfile.ZipInfo(name),data,compress_type=zipfile.ZIP_DEFLATED)
        z.writestr(zipfile.ZipInfo('SHA256SUMS.txt'),'\n'.join(sums)+'\n')
    with zipfile.ZipFile(dest) as z: require(z.testzip() is None,'CRC mismatch')
    return dict(archive=str(dest),files=len(files),sha256=digest(dest))

def blender():
    if os.getenv('STUDIO3D_BLENDER'): return os.environ['STUDIO3D_BLENDER']
    return shutil.which('blender') or next((str(p) for p in sorted(Path(
        'C:/Program Files/Blender Foundation').glob('Blender */blender.exe'),reverse=True)), 'blender')

def invoke(args,limit=90,cwd=ROOT):
    args=list(map(str,args))
    env={k:v for k,v in os.environ.items() if not any(x in k.upper() for x in
             ('TOKEN','SECRET','PASSWORD','_KEY','NODE_OPTIONS','PYTHONPATH','BLENDER_USER_SCRIPTS'))}
    try:
        proc=subprocess.Popen(args,cwd=cwd,env=env,shell=False,stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,stderr=subprocess.STDOUT,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    except FileNotFoundError as e: raise Missing('Missing '+Path(args[0]).name) from e
    buf=bytearray()
    def copy():
        while chunk:=proc.stdout.read(16384):
            buf.extend(chunk)
            if len(buf)>2_000_000:
                proc.kill()
                break
    drain=threading.Thread(target=copy,daemon=True)
    drain.start()
    try:
        proc.wait(timeout=limit)
    except subprocess.TimeoutExpired as e:
        proc.kill()
        proc.wait()
        raise Exhausted('Process deadline exceeded') from e
    finally:
        drain.join(timeout=3)
        proc.stdout.close()
    txt=buf.decode('utf-8','replace')
    if proc.returncode:
        if 'Cannot find package' in txt or 'Executable doesn' in txt: raise Missing(txt[-600:])
        raise RuntimeError(Path(args[0]).name+' failed '+txt[-1300:])
    return txt

def gpu():
    try:
        data=invoke(['nvidia-smi','--query-gpu=name,memory.total,memory.free,driver_version',
                     '--format=csv,noheader,nounits'],6).splitlines()[0].split(', ')
        return dict(name=data[0],total_mib=int(data[1]),free_mib=int(data[2]),driver=data[3])
    except (Missing,RuntimeError,Exhausted,IndexError,ValueError):return None

def ram():
    if os.name=='nt':
        fields=(ctypes.c_uint64*8)()
        fields[0]=ctypes.sizeof(fields)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(fields)):
            return dict(total_mib=fields[1]>>20,free_mib=fields[2]>>20)
    if hasattr(os,'sysconf'):
        return dict(total_mib=os.sysconf('SC_PHYS_PAGES')*os.sysconf('SC_PAGE_SIZE')>>20)

def doctor():
    tools={}
    for name,cmd in {'blender':[blender(),'--version'],'node':['node','-v'],
        'ffmpeg':['ffmpeg','-version'],'ffprobe':['ffprobe','-version'],
        'browser':['node','web/runner.ts','.','doctor']}.items():
        try:
            result=invoke(cmd,20).strip()
            tools[name]=parse(result.splitlines()[-1]) if name=='browser' else result.splitlines()[0]
        except (Missing,RuntimeError,Exhausted,ValueError): tools[name]=None
    return dict(studio3d=VERSION,os=platform.platform(),python=sys.version.split()[0],tools=tools,
        gpu=gpu(),ram=ram(),disk_free_mib=shutil.disk_usage(ROOT).free>>20,
        build=(ROOT/'.build/app.js').is_file(),endpoint='disabled unless explicit')

def guard(folder,limits,used):
    for k in ('attempts','seconds','tokens'):
        if used[k]>=limits[k]:raise Exhausted(k+' limit')
    if shutil.disk_usage(folder).free < limits['reserve_mib']*1048576: raise Exhausted('Disk reserve')
    if limits['vram_free_mib']:
        g=gpu()
        if not g:raise Missing('GPU telemetry unavailable')
        if g['free_mib']<limits['vram_free_mib']:raise Exhausted('VRAM reserve')

@contextlib.contextmanager
def serial():
    import sqlite3
    p=Path(tempfile.gettempdir())/('studio3d-'+stamp(str(Path.home()))[:12]+'.lock')
    require(not p.is_symlink(),'Invalid lock')
    db=sqlite3.connect(p,timeout=1)
    try:
        try:db.execute('BEGIN IMMEDIATE')
        except sqlite3.OperationalError as e:raise Exhausted('Local renderer or inference busy') from e
        yield
    finally:db.close()
