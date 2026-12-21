import * as T from 'three';
import {expedition} from './quest.js';
import {coast} from './coast.js';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
const params = new URLSearchParams(location.search), test=params.has('test');
const canvas = new T.WebGLRenderer({antialias:true,preserveDrawingBuffer:true});
canvas.setSize(innerWidth,innerHeight);
canvas.shadowMap.enabled=true;
canvas.shadowMap.type=T.PCFShadowMap;
canvas.toneMapping=T.ACESFilmicToneMapping;
canvas.toneMappingExposure=1.16;
document.body.appendChild(canvas.domElement);
const gl=canvas.getContext(), info=gl.getExtension('WEBGL_debug_renderer_info');
const gpu=info? gl.getParameter(info.UNMASKED_RENDERER_WEBGL):gl.getParameter(gl.RENDERER);
const scene = new T.Scene(), sky = new T.Color(0xffdbac);
scene.background=sky;
scene.fog=new T.FogExp2(0xffdec2,.032);
const key=new T.DirectionalLight(0xffdeae,3.1);
key.position.set(-5,8,5);
key.castShadow=true;
Object.assign(key.shadow.camera,{left:-8,right:8,bottom:-8,top:8,near:.2,far:32});
key.shadow.mapSize.set(1536,1536);
key.shadow.normalBias=.011;
scene.add(key,new T.HemisphereLight(0xc8edff,0x92818c,1.65));
const loaded=await new GLTFLoader().loadAsync('/gate.glb');
const model=loaded.scene;
scene.add(model);
scene.updateMatrixWorld(true);
const camera=loaded.cameras[0] as T.PerspectiveCamera;
const control=camera.clone();
const item=(name:string)=>model.getObjectByName(name)!;
const bounds=(o:T.Object3D)=>new T.Box3().setFromObject(o,true);
const slabs=['approach','landing','exit'].map(n=>bounds(item(n)));
const walls:T.Box3[]=[], profile:T.Mesh[]=[], rings:T.Mesh[]=[];
model.traverse(o=>{
 if(o instanceof T.Mesh){
    o.castShadow=!/Water|Glint/.test(o.name); o.receiveShadow=true;
    if(/^(Pier|Capital|Wing|Beacon|Vault)/.test(o.name))walls.push(bounds(o));
    if(/^(Pier|Capital|Vault|Reveal|Archivolt)/.test(o.name))profile.push(o);
    if(/^Orbit/.test(o.name))rings.push(o);
 }
});
const heart=item('heart');
const origin=heart.position.clone();
const light = new T.PointLight(0x78fff9,4,5);
const crownHeight=Math.max(...profile.map(o=>bounds(o).max.y));
light.position.copy(origin); scene.add(light);
const state={x:0,z:4.3,y:0,steps:0,lit:false,paused:false,blocked:0};
const pressed=new Set<string>();
function walkable(x:number,z:number,feet:number){
 const ground=slabs.filter(b=>x>=b.min.x+.24&&x<=b.max.x-.24&&z>=b.min.z&&z<=b.max.z);
 const y=Math.max(...ground.map(b=>b.max.y));
 const body=new T.Box3(new T.Vector3(x-.24,y+.01,z-.24),new T.Vector3(x+.24,y+1.82,z+.24));
 return !ground.length||Math.abs(y-feet)>.19||walls.some(w=>w.intersectsBox(body))?null:y;
}
const quest=params.has('quest')?expedition(scene,state,walkable):undefined;
const tide=quest||params.has('coast')?coast(scene,model):undefined;
if(tide){camera.far=Math.max(camera.far,110);camera.updateProjectionMatrix()}
if(quest){camera.fov=65;camera.updateProjectionMatrix()}
if(quest)document.querySelector('aside p')!.textContent='WASD walk · H route · E ignite · F mist · K save · L load · P pause · R reset';
function step(dx:number,dz:number){
 if(state.paused)return;
 const x=state.x+dx,z=state.z+dz;
 const y=walkable(x,z,state.y);
 if(y===null){state.blocked++;return;}
 Object.assign(state,{x,y,z}); state.steps++;
 quest?.moved();
}
const hud=document.querySelector('output')!;
function keyboard(k:string){
 if(k==='p'){state.paused=!state.paused; pressed.clear();}
 if(k==='r')Object.assign(state,{x:0,z:4.3,y:0,steps:0,lit:false,paused:false,blocked:0});
 if(state.paused)return;
 if(quest && 'rhfekl'.includes(k))quest.key(k);
 if(!quest && k==='e' && Math.hypot(state.x,state.z+1.65)<2.35&&!params.has('stuck'))state.lit=!state.lit;
 if(k==='w')step(0,-.1); if(k==='s')step(0,.1);
 if(k==='a')step(-.1,0); if(k==='d')step(.1,0);
}
addEventListener('keydown',e=>{if(e.repeat)return;const k=e.key.toLowerCase();keyboard(k);pressed.add(k);});
addEventListener('keyup',e=>pressed.delete(e.key.toLowerCase()));
addEventListener('blur',()=>pressed.clear());
addEventListener('resize',()=>{canvas.setSize(innerWidth,innerHeight);camera.aspect=innerWidth/innerHeight;camera.updateProjectionMatrix()});
const draw=()=>canvas.render(scene,camera);
function walk(){
 camera.position.set(state.x,1.57+state.y,state.z);
 camera.lookAt(state.x,(quest?1.13:1.99)+state.y,state.z-3);
 if(quest?.flags.complete)camera.lookAt(0,2.15,-10);
 light.intensity=state.lit?28:1;
 heart.scale.setScalar(state.lit?1.55:1);
 hud.textContent=state.paused?'Paused':quest?quest.display():state.lit?'Beacon lit':'Approach the orbit';
 draw();
}
function shot(frame:number){
 const a=2*Math.PI*frame/180;
 tide?.(a);
 camera.position.set(3.4*Math.sin(a-.8),2.7+.74*Math.cos(a),12.2+1.32*Math.cos(a));
 camera.lookAt(0,2.19,0);
 heart.position.y=origin.y+.36*Math.cos(a);
 for(let i=0;i<rings.length;i++)rings[i].rotation.y=i*.63+(i%2?1:-1)*a;
 const pulse=Math.exp(-Math.pow((frame%180-90)/3,2));
 light.position.copy(heart.position); light.intensity=4+48*pulse;
 heart.scale.setScalar(1+.54*pulse); draw();
 const uv=heart.getWorldPosition(new T.Vector3()).project(camera);
 return {frame,camera:camera.position.toArray(),prop:heart.position.toArray(),pulse,uv:uv.toArray(),
    crown:new T.Vector3(0,crownHeight,.58).project(camera).y};
}
function capture(view:string,pass:string){
 camera.copy(control);
 if(view==='joint'){camera.position.set(.045,.055,1.295);camera.lookAt(0,.001,.992);camera.fov=18;}
 if(view==='side'){camera.position.set(-7.8,3.1,7.8);camera.lookAt(0,2,0);camera.fov=31;}
 camera.updateProjectionMatrix();
 const keep=scene.fog, hidden:T.Mesh[]=[];
 let mat:T.Material|undefined;
 if(pass!=='beauty'){
   scene.fog=null;scene.background=new T.Color(0);
   if(pass==='profile'){
     model.traverse(o=>{if(o instanceof T.Mesh&&!profile.includes(o)){hidden.push(o);o.visible=false}});
     mat=new T.MeshBasicMaterial({color:0xffffff,toneMapped:false});
   }
   if(pass==='depth')mat=new T.ShaderMaterial({vertexShader:'varying float z; void main(){vec4 v=modelViewMatrix*vec4(position,1.); z=-v.z; gl_Position=projectionMatrix*v;}',fragmentShader:'varying float z; void main(){gl_FragColor=vec4(vec3(1.-clamp(z/23.,0.,1.)),1.);}'});
   if(pass==='normal')mat=new T.MeshNormalMaterial();
   if(pass==='wire')mat=new T.MeshBasicMaterial({wireframe:true,color:0x83e7da});
   scene.overrideMaterial=mat!;
 }
 key.castShadow=view!=='joint';
 draw();
 key.castShadow=true;
 scene.overrideMaterial=null;scene.background=sky;scene.fog=keep;mat?.dispose();hidden.forEach(o=>o.visible=true);
 return canvas.domElement.toDataURL();
}
async function timed(n:number){
 const times:number[]=[];
 for(let i=0;i<n+25;i++){
   times.push(await new Promise<number>(r=>requestAnimationFrame(r)));shot(i);
 }
 return times.slice(25).map((v,i)=>v-times[i+24]);
}
if(test){
 document.querySelector('aside')!.hidden=true;
 Object.assign(window,{lab:{state,walk,shot,capture,timed,gpu,slabs,quest,revision:T.REVISION,
   profile:profile.map(o=>[o.name,bounds(o).min.toArray(),bounds(o).max.toArray()]),
   size:()=>[canvas.domElement.width,canvas.domElement.height],frame:(i:number)=>[shot(i),canvas.domElement.toDataURL()]}});
}else{
 let last=0,previous=0,phase=0;
 canvas.setAnimationLoop(t=>{
   if(!state.paused){phase+=Math.min(t-previous,80)*Math.PI/3000;tide?.(phase)}
   previous=t;
   if(t-last>39){for(const k of pressed)if(['w','a','s','d'].includes(k))keyboard(k);last=t}
   walk();
 });
}
