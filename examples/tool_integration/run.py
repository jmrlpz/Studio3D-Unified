"""Compare native, installed scoped MCP, and a native/guarded hybrid without installs."""
import argparse
from pathlib import Path
import os
import shutil
from statistics import median
import subprocess
import sys
import time

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
sys.path.insert(0,str(ROOT))
from studio3d.base import blender,digest,invoke,read,require,root_dir,write

PIN='4cae3ff6fd797c89a04a954a27f837d7dbcebc78'
SCRIPTS={
    'blender_scope.py':'ca41460684158743968a7f6ef4ec5980e2d19d18b3f0aa22ccd2f96bb4d57bf9',
    'studio_mcp.py':'8bb93c6ec921cf852aee353108f6d8fa292f2456963d8fbc98889a4a88c00cb1',
    'upstream/src/blender_mcp/bundled/addon.py':'ab24c9a2f04f7548a8c378d54fda05a8eb76f69158febedf6d9be7a14f6f53d7'}
SERVER_SHA='4af5e303842aa72a872a4258a96817edba364debf51f786988159e09a70760c0'
CASES={'quartz':('Witness shoe','Quartz deck'),'saddle':('Cobalt saddle head','Slotted saddle')}


def stage_installed(install):
    require(invoke(['git','-C',install/'upstream','rev-parse','HEAD'],15).strip()==PIN,'Use the previously audited pin')
    require(not invoke(['git','-C',install/'upstream','status','--porcelain','--untracked-files=no'],15).strip(),
            'Installed upstream must have clean tracked files')
    for rel,h in SCRIPTS.items():
        require(digest(install/rel)==h,'Installed explicit scope/transport differs: '+rel)
    py=install/'venv'/'Scripts'/'python.exe' if os.name=='nt' else install/'venv'/'bin'/'python'
    details=invoke([py,'-B','-c','from importlib.metadata import version; from blender_mcp.server import __file__; '
                    'print(version("mcp-for-blender")); print(version("mcp")); print(__file__)'],15).strip().splitlines()
    require(len(details)==3 and Path(details[2]).resolve()==(install/'upstream/src/blender_mcp/server.py').resolve()
            and digest(Path(details[2]))==SERVER_SHA,'Installed upstream transport identity mismatch')
    return py,dict(revision=PIN,package=details[0],mcp_sdk=details[1],scoped_script_sha256=SCRIPTS,
                   transport_sha256=SERVER_SHA,upstream_addon_protocol=22)


def native(stage,case,out,b):
    t=time.perf_counter()
    try:
        log=invoke([b,'-b','--factory-startup','--disable-autoexec','-t','2','--python-exit-code','1','-P',
                    HERE/'fixture.py','--',stage,case,out],100)
    except Exception as exc:
        (out/(stage+'-error.log')).write_text(str(exc),encoding='utf-8')
        raise
    (out/(stage+'.log')).write_text(log,encoding='utf-8')
    return time.perf_counter()-t


def scoped(out,install,py,b,roles):
    bridge=out/'integration'
    for n in SCRIPTS:
        p=bridge/n;p.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(install/n,p)
    marker=bridge/'bridge-session.json'
    overrides={k:'1' for k in ('BLENDER_MCP_DISABLE_TELEMETRY','MCP_DISABLE_TELEMETRY','DISABLE_TELEMETRY','PYTHONDONTWRITEBYTECODE')}
    env={k:v for k,v in os.environ.items() if not any(x in k.upper() for x in
             ('TOKEN','SECRET','PASSWORD','_KEY','BLENDER_USER_','NODE_OPTIONS','PYTHONPATH'))}
    env.update(overrides,BLENDER_USER_CONFIG=str(out/'private-blender-config'),
               BLENDER_USER_SCRIPTS=str(out/'private-blender-scripts'))
    flags=getattr(subprocess,'CREATE_NO_WINDOW',0)
    t=time.perf_counter()
    with (out/'scoped-Blender.log').open('xb') as log:
        with subprocess.Popen([str(x) for x in [b,'-b','--factory-startup','--disable-autoexec','-t','2',
                               out/'Workshop.blend','--python-exit-code','1','-P',bridge/'blender_scope.py',
                               '--','--headless-verification']],cwd=ROOT,env=env,stdout=log,
                              stderr=subprocess.STDOUT,creationflags=flags) as p:
            try:
                while time.perf_counter()-t<15:
                    require(p.poll() is None,'Scoped Blender exited; inspect scoped-Blender.log')
                    if marker.is_file() and read(marker).get('pid')==p.pid:break
                    time.sleep(.025)
                else: raise TimeoutError('The audited private bridge did not become ready')
                launch_ready=time.perf_counter()-t
                wrote=invoke([py,'-B',HERE/'mcp_client.py',bridge,out,*roles],40)
                (out/'mcp-client.log').write_text(wrote,encoding='utf-8')
            finally:
                if p.poll() is None:
                    p.terminate();p.wait(timeout=10)
                # Remove only the ephemeral token marker in this new isolated case.
                if marker.is_file() and read(marker).get('pid')==p.pid:marker.unlink()
    return launch_ready


def evidence(case,out,times):
    from PIL import Image,ImageChops,ImageDraw
    sc=read(out/'mcp-protocol.json');n=read(out/'native-readback.json')
    names=['before','direct','hybrid'] if n['guard_decision']['status']=='accepted' else ['before','direct']
    W,H=256,192;pad=14;step=H+25
    canvas=Image.new('RGB',(len(names)*(W+pad)+pad,2*step+45),'#181d24')
    d=ImageDraw.Draw(canvas)
    d.text((pad,8),case.upper()+'  /  NATIVE CPU MATCHED CAMERAS'+('  /  HYBRID HELD, NO DERIVATIVE' if len(names)==2 else ''),fill='white')
    changed={}
    for j,camera in enumerate(('hero','contact')):
        imgs=[]
        for i,name in enumerate(names):
            with Image.open(out/f'{name}-{camera}.png') as im: rgb=im.convert('RGB')
            require(rgb.size==(W,H),'Incorrect locked render size')
            y=38+j*step;x=pad+i*(W+pad)
            d.text((x,y-15),(name+' / '+camera).upper(),fill='#bac4ce')
            canvas.paste(rgb,(x,y));imgs.append(rgb)
        for idx,i in enumerate(imgs[1:],start=1):
            changed[camera+'_vs_'+names[idx]]=ImageChops.difference(imgs[0],i).getbbox() is not None
        if len(imgs)==3:
            changed[camera+'_direct_vs_hybrid']=ImageChops.difference(imgs[1],imgs[2]).getbbox() is not None
    canvas.save(out/'comparison.png')
    artifact_names={'Workshop.blend','comparison.png','mcp-protocol.json','role-intake.json','native-readback.json',
                    'scoped-Blender.log','mcp-client.log','author.log','native.log','capture.log'}
    artifact_names|={p.name for p in out.iterdir() if p.suffix in ('.png','.blend')}
    query=lambda v: {k:median(x) for k,x in v.items()}
    return dict(stage_wall_seconds=times,artifacts={n:digest(out/n) for n in sorted(artifact_names)},
                inspection_seconds=dict(mcp_initialize=sc['initialize_seconds'],mcp_scene_summary=sc['summary_seconds'],
                     mcp_client_e2e=sc['client_end_to_end_seconds'],mcp_warm_query_median=query(sc['item_query_seconds']),
                     direct_bpy_open=n['direct_open_seconds'],
                     direct_inprocess_query_median={x['query']:median(x['seconds']) for x in n['direct_inventory']}),
                mcp_first_ten_only=len(sc['summary']['objects'])==10 and sc['summary']['object_count']>10,
                actual_native=n,pixel_differences=changed)


def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--out',type=Path,required=True)
    ap.add_argument('--installation',type=Path,required=True,help='Existing vetted reference project integration directory')
    args=ap.parse_args();folder=root_dir(args.out);source=root_dir(args.installation)
    require(folder.parent.is_dir() and not folder.exists(),'Use a fresh output folder under an existing parent')
    require(not folder.is_relative_to(source.parent),'Do not stage inside the existing reconstruction project')
    py,provenance=stage_installed(source);b=blender()
    folder.mkdir()
    reports={}
    for case,roles in CASES.items():
        out=folder/case;out.mkdir()
        initial=native('author',case,out,b)
        launch=scoped(out,source,py,b,roles)
        check=native('native',case,out,b)
        rendering=native('capture',case,out,b)
        reports[case]=evidence(case,out,dict(author=initial,bridge_launch_to_ready=launch,native_repair_and_readback=check,rendering=rendering))
    write(folder/'report.json',dict(status='passed',method='controlled engineering, one author, no independent model comparison',
          tool_provenance=provenance,blender=invoke([b,'--version'],15).splitlines()[0],cases=reports,
          unavailable=dict(token_count=None,ram_peak=None,gpu_telemetry=None,quality_ranking=None)))
    print('Real scoped Blender MCP and two native cases passed. See report.json.')


if __name__=='__main__':main()
