import * as T from 'three';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';

const meta=await fetch('/scene.json').then(r=>{if(!r.ok)throw Error('Scene receipt missing');return r.json()});
if(meta.scene_id!=='studio3d.coastal-sanctuary.01') throw Error('Unexpected scene identity');
import {railPlayer} from '/rail.mjs';
import {tidalField} from '/water.js';
import {toCreasedNormals} from 'three/addons/utils/BufferGeometryUtils.js';
const bytes=await fetch('/Sanctuary.glb').then(r=>r.arrayBuffer());
const identity=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes)),n=>n.toString(16).padStart(2,'0')).join('');
if(identity!==meta.artifacts['Sanctuary.glb'])throw Error('Scene receipt mismatch');
const model=(await new GLTFLoader().parseAsync(bytes,'/')).scene;
const view=new T.WebGLRenderer({antialias:true,powerPreference:'high-performance'});
view.setPixelRatio(Math.min(devicePixelRatio,1.5));
view.setSize(innerWidth,innerHeight);
view.shadowMap.enabled=true;
view.shadowMap.type=T.PCFShadowMap;
view.toneMapping=T.ACESFilmicToneMapping;
view.toneMappingExposure=1.08;
document.querySelector('main').prepend(view.domElement);
const scene=new T.Scene();
scene.add(model);
scene.background=new T.Color(0xb0bfcb);
scene.fog=new T.FogExp2(0xb0bfcb,.016);
const shadow=new T.DirectionalLight(0xffdec0,3);
shadow.position.set(-11,13,7);
shadow.castShadow=true;
Object.assign(shadow.shadow.camera,{left:-12,right:12,top:12,bottom:-12,near:.1,far:48});
shadow.shadow.mapSize.set(1536,1536);
shadow.shadow.bias=-.00035;
shadow.shadow.normalBias=.024;
scene.add(shadow,new T.HemisphereLight(0xbbdcff,0x565044,2.05));
const cam=new T.PerspectiveCamera(49,innerWidth/innerHeight,.07,145);
cam.rotation.order='YXZ';
const wind={value:0},water=[];
function weather(s){
 s.vertexShader='varying vec3 stoneP;\n'+s.vertexShader.replace('#include <begin_vertex>',
   '#include <begin_vertex>\n stoneP=(modelMatrix*vec4(position,1.)).xyz;');
 s.fragmentShader=`varying vec3 stoneP;
 float hash3(vec3 p){
    p=fract(p*.1031);p+=dot(p,p.yxz+33.33);return fract((p.x+p.y)*p.z);
 }
 float deposit(vec3 p){
    vec3 i=floor(p),t=fract(p);t=t*t*(3.-2.*t);
    vec3 dx=vec3(1.,0.,0.),dy=dx.yxz,dz=dx.zyx;
    return mix(mix(mix(hash3(i),hash3(i+dx),t.x),mix(hash3(i+dy),hash3(i+dx+dy),t.x),t.y),
      mix(mix(hash3(i+dz),hash3(i+dx+dz),t.x),mix(hash3(i+dy+dz),hash3(i+dx+dy+dz),t.x),t.y),t.z);
 }
`+s.fragmentShader.replace('#include <color_fragment>',`#include <color_fragment>
    float coarse=deposit(stoneP*vec3(1.9,.75,1.9));
    float chips=deposit(stoneP*14.+coarse);
    float grain=deposit(stoneP*63.);
    diffuseColor.rgb*=.45+.44*coarse+.51*chips+.23*grain;
    float splash=1.-smoothstep(-2.57,-1.8,stoneP.y+.23*coarse);
    diffuseColor.rgb=mix(diffuseColor.rgb,diffuseColor.rgb*vec3(.36,.48,.47),splash);
    float matting=smoothstep(.53,.74,coarse*.6+chips*.28+.12*grain)*(1.-smoothstep(-.1,1.3,stoneP.y));
    diffuseColor.rgb=mix(diffuseColor.rgb,vec3(.078,.107,.035),matting*.69);
 `);
}
model.traverse(o=>{
 if(!o.isMesh)return;
 o.receiveShadow=true;
 o.castShadow=!/^(Tide.surface|Wave.contact)/i.test(o.name);
 if(/^Tide.surface/i.test(o.name)){o.visible=false;water.push(o)}
 if(/^Wave.contact/i.test(o.name))o.visible=false;
 const attrs=o.geometry.attributes;
 if(o.material.name.startsWith('Bedrock')){
    if(attrs.color)o.material.color.setRGB(1,1,1);
    o.geometry=toCreasedNormals(o.geometry,.82);
 }
 if(/Bedrock|sandstone|grit|Cliff beds/.test(o.material.name))o.material.onBeforeCompile=weather;
 if(/sedge|ivy leaf/i.test(o.material.name)){
   o.material.side=T.DoubleSide;
   o.material.onBeforeCompile=s=>{
     s.uniforms.wind=wind;
     s.vertexShader='uniform float wind;\n'+s.vertexShader.replace('#include <begin_vertex>',
       '#include <begin_vertex>\n transformed.x+=.012*sin(wind+position.x*2.+position.z*3.)*sin(position.y*8.);');
   }
 }
});
const tide=tidalField(scene,meta.shore||[]);
const lamp=new T.PointLight(0xff9b45,0,5);
lamp.position.set(0,1.63,-5.85);scene.add(lamp);
const brazier=new T.Mesh(new T.CylinderGeometry(.146,.068,.15,20),new T.MeshStandardMaterial({color:0x69442f,roughness:.52,metalness:.6}));
brazier.position.set(0,1.413,-5.85);scene.add(brazier);
const flame=new T.Mesh(new T.IcosahedronGeometry(.097,2),new T.MeshBasicMaterial({color:0xffdf82}));
flame.scale.y=1.64;lamp.add(flame);
const saveKey=meta.scene_id+'.'+identity;
let lit=false;
function feedback(){
 if(!lit)return;
 const done=player.y<-4;
 field('#status').textContent=done?'Vigil complete · the coastal path is lit':'Vigil restored · return to the sea';
}
let mode='tour', yaw=Math.PI, pitch=-.08, phase=0, animated=true, paused=false, passes=0, blocked=0;
const rail=meta.camera_rail?railPlayer(meta.camera_rail):null;
const level=y=>(meta.route.stairs||[]).reduce((v,[start,h])=>y>=start?h:v,0);
const toT=(a)=>new T.Vector3(a[0],a[2],-a[1]);
function pose(eye,aim){cam.position.copy(toT(eye));cam.lookAt(toT(aim))}
const positions=[[7.15,-12.75,2.15],[3.1,-9,2.1],[.18,-4.1,1.81],[-.18,1.6,1.74]];
const targets=[[-.44,.62,1.33],[0,.2,1.85],[0,1.28,1.92],[-.50,6.3,1.82]];
const path=new T.CatmullRomCurve3(positions.map(toT));
const look=new T.CatmullRomCurve3(targets.map(toT));
const spawnY=meta.route.y[0]+.57; const player={x:0,y:spawnY,blocked:0,entered:false};
const bounds=meta.route;
const body=.24;
const held=new Set();
let speed=2.4;
function canStep(x,y){
 if(!Number.isFinite(x)||!Number.isFinite(y)||x<bounds.x[0]+body||x>bounds.x[1]-body||y<bounds.y[0]+body||y>bounds.y[1]-body)return false;
 if(bounds.objective&&Math.abs(x)<1.04&&y>5.25)return false;
 if(Math.abs(y-bounds.entrance_y)<.55+body &&
    (x < bounds.threshold_clear_x[0]+body || x > bounds.threshold_clear_x[1]-body))return false;
 return true;
}
function move(dx,dy){
 const n=Math.max(1,Math.ceil(Math.hypot(dx,dy)/.07));
 for(let j=0;j<n;j++){
   const x=player.x+dx/n,y=player.y+dy/n;
   if(canStep(x,y)){
    if(player.y<0&&y>=0)player.entered=true;
    player.x=x; player.y=y; passes++;feedback();
   } else {blocked++;player.blocked++;}
 }
}
function tickPlayer(dt){
 let f=+held.has('KeyW')-+held.has('KeyS'), side=+held.has('KeyD')-+held.has('KeyA');
 const m=Math.hypot(f,side)||1; f*=speed*dt/m;side*=speed*dt/m;
 const x=-Math.sin(yaw)*f+Math.cos(yaw)*side, y=Math.cos(yaw)*f+Math.sin(yaw)*side;
 if(x||y)move(x,y);
}
view.info.autoReset=false;
const gl=view.getContext(), ext=gl.getExtension('WEBGL_debug_renderer_info');
const gpu=ext?gl.getParameter(ext.UNMASKED_RENDERER_WEBGL):gl.getParameter(gl.RENDERER);
let frame=performance.now();const frameMs=[];
function render(now){
 const elapsed=now-frame;frame=now;
 const dt=Math.min(.05,Math.max(0,elapsed/1000));
 if(!paused){if(animated)phase+=dt;if(mode==='walk')tickPlayer(dt);}
 const t=Math.min(1,phase/7.0);
 if(mode==='tour'){
   if(rail){
     rail.seek(phase);rail.apply(cam);
   }else{
     cam.position.copy(path.getPoint(t));cam.lookAt(look.getPoint(t));
   }
 }else if(mode==='walk'){
   const rise=(level(player.y-.09)+level(player.y)+level(player.y+.09))/3;
   cam.position.set(player.x,1.67+rise,-player.y);if(cam.fov!==49){cam.fov=49;cam.updateProjectionMatrix();}
   cam.rotation.set(pitch,yaw,0,'YXZ');
 }
 tide(phase);wind.value=phase*Math.PI;
 flame.visible=lit;lamp.intensity=lit?7+.35*Math.sin(phase*Math.PI*3):0;
 view.info.reset();view.render(scene,cam);
 if(elapsed>0){frameMs.push(elapsed);if(frameMs.length>360)frameMs.shift();}
 requestAnimationFrame(render);
}
function reset(){phase=0;lit=false;player.x=0;player.y=spawnY;player.entered=false;player.blocked=0;blocked=0;passes=0;yaw=0;pitch=0;held.clear();}
reset();requestAnimationFrame(render);
const field=id=>document.querySelector(id);
field('#tour').onclick=()=>{mode='tour';reset();note('Cinematic · Explore to restore the vigil')};
field('#walk').onclick=()=>{mode='walk';reset();view.domElement.requestPointerLock?.();
 field('#status').textContent='Climb the stairs and press E at the altar to relight the vigil.'};
field('#speed').oninput=e=>{speed=Number(e.target.value)};
view.domElement.onclick=()=>{if(mode==='walk')view.domElement.requestPointerLock?.()};
field('#pause').onclick=()=>{paused=!paused;field('#pause').textContent=paused?'Resume':'Pause';};
field('#tide').oninput=e=>{animated=e.target.checked};
field('#fog').oninput=e=>{scene.fog.density=Number(e.target.value)};
field('#quality').oninput=e=>{const q=e.target.value;view.setPixelRatio(q==='high'?Math.min(devicePixelRatio,1.5):.80);view.shadowMap.enabled=q==='high';view.setSize(innerWidth,innerHeight);};
function profile(){
 const ordered=[...frameMs].sort((a,b)=>a-b);
 const p=f=>ordered[Math.max(0,Math.ceil(ordered.length*f)-1)]??null;
 const {calls,triangles}=view.info.render;
 return {median:p(.5),p95:p(.95),p99:p(.99),sample_count:ordered.length,gpu,calls,triangles,
   screen:[view.domElement.width,view.domElement.height], scope:'browser frame interval, not GPU timing'};
}
function saveWalk(){
 if(mode!=='walk')return false;
 try{localStorage.setItem(saveKey,JSON.stringify({version:1,x:player.x,y:player.y,yaw,pitch,lit,entered:player.entered}));return true}catch{return false}
}
function loadWalk(){
 try{
  const s=JSON.parse(localStorage.getItem(saveKey)||'null');
  if(!s||s.version!==1||![s.x,s.y,s.yaw,s.pitch].every(Number.isFinite)||!canStep(s.x,s.y)||
     Math.abs(s.pitch)>1.45||typeof s.lit!=='boolean'||typeof s.entered!=='boolean'||((s.lit||s.y>=0)&&!s.entered))return false;
  mode='walk';player.x=s.x;player.y=s.y;yaw=s.yaw;pitch=s.pitch;player.entered=s.entered;lit=s.lit;held.clear();return true;
 } catch{return false;}
}
const note=text=>field('#status').textContent=text;
field('#save').onclick=()=>note(saveWalk()?'Vigil saved':'Cannot save here');
field('#load').onclick=()=>note(loadWalk()?'Walk restored. Click the scene to look around.':'No valid save for this scene');
addEventListener('keydown',e=>{
 if(/^Key[WASD]$/.test(e.code)){held.add(e.code);e.preventDefault()}
 if(!paused&&mode==='walk'&&e.code==='KeyE'){
    if(bounds.objective&&player.entered&&Math.hypot(player.x,player.y-bounds.objective[1])<1.35){
        lit=true;pitch=-.46;feedback()
    }else note('Move closer to the altar')
 }
});
addEventListener('keyup',e=>held.delete(e.code));
addEventListener('blur',()=>held.clear());
addEventListener('mousemove',e=>{
 if(document.pointerLockElement===view.domElement){yaw-=e.movementX*.0023;pitch=T.MathUtils.clamp(pitch-e.movementY*.0023,-1.45,1.45);}
});
addEventListener('resize',()=>{cam.aspect=innerWidth/innerHeight;cam.updateProjectionMatrix();view.setSize(innerWidth,innerHeight);});
setInterval(()=>{const q=profile();field('#fps').textContent=q.median?Math.round(1000/q.median)+' fps · '+q.calls+' draws':'—';},450);
field('#status').textContent='Editable source available separately. WASD to walk, Esc to unlock.';
if(new URLSearchParams(location.search).has('qa')){
 window.sanctuaryQA={reset:()=>{reset();mode='walk';},move,state:()=>({mode,phase,paused,animated,lit,elevation:level(player.y),water:water.length,blocked,passes,...player}),profile,saveWalk,loadWalk,saveKey,
   clearProfile:()=>{frameMs.length=0},
   frame:i=>{
     paused=true;mode='tour';phase=i/meta.fps;rail.seek(phase);rail.apply(cam);
     tide(phase);wind.value=phase*Math.PI;flame.visible=false;lamp.intensity=0;
     view.render(scene,cam);return view.domElement.toDataURL('image/png');
   },
   view:(id)=>{const q=meta.camera_controls[id];if(!q)throw Error('unknown camera');mode='fixed';cam.matrixAutoUpdate=true;
      const a=q.camera_to_world;const pos=[a[3],a[7],a[11]];pose(pos,[pos[0]-a[2],pos[1]-a[6],pos[2]-a[10]]);
      cam.fov=T.MathUtils.radToDeg(2*Math.atan(Math.tan(T.MathUtils.degToRad(q.horizontal_fov_deg/2))/cam.aspect));cam.updateProjectionMatrix();
   }};
}
