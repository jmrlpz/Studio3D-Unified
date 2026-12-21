"""Route compact excerpts; keep reference tables on disk."""
from .base import *
import re

def route(*terms,limit=3):
    query=set(re.findall(r'[a-z0-9]+',' '.join(terms).lower()))
    found=[]
    skills=ROOT/'plugins/studio3d-workshop/skills'
    registry=read(skills/'photorealism/references/routes.json')
    for p in skills.glob('*/SKILL.md'):
        data=p.read_text(encoding='utf8').split('---',2)[-1].strip()
        head=data.split('\n\n')[0]
        tokens=set(re.findall(r'[a-z0-9]+',(p.parent.name+' '+head).lower()))
        row=registry[p.parent.name].copy()
        photo=row.pop('photo',None)
        recovery=row.pop('recovery',None)
        continuity=row.pop('continuity',None)
        finish=row.pop('finish',None)
        boost=0
        if p.parent.name=='environment-design' and query.intersection({'tabletop','brief','furnish','interior'}):
            row=dict(terms=['tabletop','brief','furnish','interior'],command='scene',entry='studio3d',
                     input='--brief examples/lamplight.txt --out NEW',result='selected.blend, comparison.png, move.mp4',
                     fallback='Check support and sightlines using --dry-run and docs/SCENE.md')
            head='Use named relative placements. Check the camera move and held angle before adoption.'
            boost=11
        elif p.parent.name=='photorealism' and query.intersection({'turntable','product','showcase'}):
            row=dict(terms=['turntable','product','showcase'],command='make',entry='studio3d',
                     input='--input TURN.mp4 --height-m H --out NEW',result='selected.blend, preview.mp4, report.json',
                     fallback='Inspect capture/frames.json. Use a contrasting level full turn. See docs/MAKE.md')
            head='Build a lit editable display and inspect motion. Add registered plates for reversible material fitting.'
            boost=10
        elif p.parent.name == 'visual-validation' and query.intersection({'crops','protected'}):
            row.update(command='compare', input='--baseline A.png --revised B.png --captures A.json B.json --out NEW',
                       result='Matched crops and metrics.json', fallback='See docs/visual-direction.md for capture controls')
            head='Repeat --region LABEL LEFT TOP RIGHT BOTTOM for the target and protected details.'
        elif continuity and query.intersection(continuity['terms']):
            row=continuity
            boost=7
            head='Inspect the largest transition and local flash with neighboring frames before changing the animation.'
        elif finish and query.intersection(finish['terms']):
            row=finish
            boost=5
            head='Measure moving highlights. Fit only registered material slots. Inspect witness vetoes and protected regions.'
        elif recovery and query.intersection(recovery['terms']):
            row=recovery
            head='Use optional OpenCV for images or video. Calibrated capture.json uses NumPy and Pillow. Work on a fresh derivative.'
            if query.intersection({'tracking','occlusion'}) and query.intersection({'video','motion','tracking','clip'}):
                row['input']='--input CLIP --track ID X Y --out NEW'
                head='Use FFmpeg and OpenCV. Divide first-frame coordinates by width and height. Repeat --track per target. For rotating compact saturated centers compare --shape-center in a fresh folder. Check gaps and cuts in timeline.json.'
            elif query.intersection({'photometric','fiducials'}):
                head='Capture 6–12 known light directions and a neutral tile. See docs/PRODUCTION-MATERIAL-PLATE.md for capture.json.'
        elif photo and query.intersection(photo['terms']) and not query.intersection({'fit','registered','calibrated','mask'}):
            row=photo
            head='Start with --dry-run. Only build when an open, near-axial profile matches the brief.'
        if score:=len(query&tokens)+2*len(query&set(row["terms"])):
            found.append((score+boost,p.parent.name,head,row))
    return [dict(skill=k,procedure=d,operation=row,detail='plugins/studio3d-workshop/skills/'+k+'/SKILL.md') for _,k,d,row in sorted(found,reverse=True)[:min(limit,3)]]

def manage(project,action):
    project=root_dir(project)
    require(project.is_dir(),'Existing project required')
    dest=path(project,'.agents/skills')
    specs=[]
    for folder in sorted((ROOT/'plugins/studio3d-workshop/skills').glob('studio3d-*')):
        name=folder.name
        target=path(dest,name)
        for other in [Path.home()/'.agents/skills',Path.home()/'.codex/skills',
                      *[d/'.agents/skills' for d in project.parents]]:
            if action=='install' and other.resolve()!=dest.resolve():
                require(not (other/name).exists(),'Duplicate discovery for '+name)
        files=['SKILL.md','agents/openai.yaml']
        require((folder/'SKILL.md').read_text(encoding='utf8').startswith('---\nname: '+name+'\ndescription: '),
            'Invalid skill '+name)
        if target.exists():
            require(target.is_dir() and sorted(x.relative_to(target).as_posix() for x in target.rglob('*'))==
               sorted(files+['agents']),'Extra files in '+name)
            verify(target,hashes(folder,files))
        specs.append((folder,target))
    changed=[]
    for folder,target in specs:
        if action=='install' and not target.exists():
            shutil.copytree(folder,target)
            changed.append(target.name)
        elif action=='remove' and target.exists():
            for n in ('agents/openai.yaml','SKILL.md'):path(target,n).unlink()
            (target/'agents').rmdir()
            target.rmdir()
            changed.append(target.name)
    return dict(action=action,skills=len(specs),changed=changed)

def serve(glb):
    from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
    # Serve only the three shipped modules used by the real player. The browser
    # benchmark's virtual route is not evidence that these imports can be fetched.
    chosen={'/':ROOT/'web/index.html','/gate.glb':glb}
    chosen.update({'/.build/'+name:ROOT/'.build'/name for name in ('app.js','quest.js','coast.js')})
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            key=self.path.split('?')[0]
            if self.headers.get('Host')!='127.0.0.1:'+str(self.server.server_port):return self.send_error(403)
            if key in chosen:p=chosen[key]
            elif re.fullmatch(r'/node_modules/three/(build|examples/jsm)/[\w./-]+\.js',key) and '..' not in key:
                p=path(ROOT,key[1:])
            else:return self.send_error(404)
            if not p.is_file():return self.send_error(404)
            data=p.read_bytes()
            self.send_response(200)
            self.send_header('Content-Type',{'.js':'text/javascript','.glb':'model/gltf-binary','.html':'text/html'}[p.suffix])
            self.send_header('Content-Length',str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        def log_message(self,*args):pass
    with ThreadingHTTPServer(('127.0.0.1',0),Handler) as http:
        print(encode(dict(url='http://127.0.0.1:'+str(http.server_port)+'/')),flush=True)
        http.serve_forever()

def review_patch(diff,out):
    """Accept a reviewed unified diff against an isolated TS module. Never execute it."""
    require(diff.stat().st_size<=16000 and not out.exists(),'Choose fresh output and <=16 KB patch')
    lines=diff.read_text(encoding='utf8').splitlines()
    require(lines[:2]==['--- a/web/app.ts','+++ b/web/app.ts'] and len(lines)<280,'Only web/app.ts allowed')
    require(sum(x[:1] in ('+','-') for x in lines)<=100,'Diff limit 98 edits')
    original=(ROOT/'web/app.ts').read_text(encoding='utf8').splitlines()
    merged=[];cursor=0;count=0
    for line in lines[2:]:
        if line.startswith('@@'):
            m=re.match(r'@@ -(\d+)(?:,\d+)? \+\d+(?:,\d+)? @@',line)
            require(m and cursor<=int(m[1])-1<len(original),'Invalid hunk')
            merged+=original[cursor:int(m[1])-1]
            cursor=int(m[1])-1;count+=1
        else:
            require(count and line and line[0] in ' +-','Invalid line')
            if line[0]!='+':
                require(cursor<len(original) and line[1:]==original[cursor],'Stale patch')
                cursor+=1
            if line[0]!='-':merged.append(line[1:])
    require(count and merged+original[cursor:]!=original,'No edit')
    code='\n'.join(merged+original[cursor:])+'\n'
    require(len(code)<64000 and 'new GLTFLoader()' in code and 'WebGLRenderer' in code,'Missing scene route')
    # Type-check via a virtual file in the project to resolve imports. No JS emitted.
    out.mkdir(parents=True)
    atomic(out/'app.ts',code.encode())
    invoke(['node','web/check-patch.cjs',(out/'app.ts').resolve()],30)
    return dict(typecheck=True,executed=False,sha256=digest(out/'app.ts'),runtime_review='pending')
