import * as T from 'three';
const engine=new T.WebGLRenderer({antialias:true,preserveDrawingBuffer:true});
engine.setSize(640,480);
const images:Record<string,string>={};
const V=T.Vector3;
function rig(){
 const world=new T.Scene();
 world.background=new T.Color(0x182533);
 const lamp=new T.DirectionalLight(0xffedd6,3.8);
 lamp.position.set(-3,4,5);
 world.add(lamp,new T.HemisphereLight(0xdfeaff,0x836046,1.25));
 const cam=new T.OrthographicCamera(-3.2,3.2,2.4,-2.4,.05,22);
 const view=(key:string,yaw=0)=>{
    cam.position.set(7*Math.sin(yaw),0,7*Math.cos(yaw));cam.lookAt(0,0,0);
    engine.render(world,cam);images[key]=engine.domElement.toDataURL();
 };
 return {world,lamp,cam,view};
}
function emblem(){
 const {world,cam,view}=rig();
 const mascot=new T.Group();world.add(mascot);
 const sphere=(owner:T.Group,c:number,x:number,y:number,z:number,w:number,h:number,d:number)=>{
   const o=new T.Mesh(new T.SphereGeometry(1,40,24),new T.MeshStandardMaterial({color:c,roughness:.5}));
   o.position.set(x,y,z);o.scale.set(w,h,d);owner.add(o);return o;
 };
 const gold=0xe99d42,petrol=0x187886,navy=0x12243a,ivory=0xffefbf;
 sphere(mascot,petrol,-.64,0,0,1.45,1.52,.57);
 const eyes:T.Mesh[]=[];
 for(const s of [-1,1]){
    const ear=sphere(mascot,petrol,-.64+s*.96,1.08,0,.36,.8,.3);
    ear.rotation.z=-s*.61;
    const x=-.64+s*.55;
    sphere(mascot,ivory,x,.34,.43,.58,.64,.23);
    sphere(mascot,navy,x,.34,.64,.33,.37,.16);
    eyes.push(sphere(mascot,ivory,x-.08,.47,.79,.085,.085,.05));
    for(let i=0;i<3;i++)sphere(mascot,gold,x+s*(.48-i*.08),-.39-i*.22,.41,.23,.1,.12).rotation.z=s*.51;
 }
 const beak=sphere(mascot,gold,-.64,-.25,.69,.19,.32,.19);
 const friend=new T.Group();mascot.add(friend);friend.position.set(1.94,.05,0);
 sphere(friend,gold,0,0,0,.72,.65,.46);
 sphere(friend,ivory,-.18,.15,.44,.27,.28,.09);
 const pupil=sphere(friend,navy,-.26,.15,.53,.13,.14,.08);
 const nose=sphere(friend,0xd34f25,-.66,-.055,0,.31,.135,.15);
 const ear=mascot.children[1];
 const measure=(name:string)=>{
    view(name);
    const box=new T.Box3().setFromObject(mascot,true);
    const cameraPoint=(o:T.Object3D)=>{
       const p=o.getWorldPosition(new V()).project(cam);return [(p.x+1)*320,(1-p.y)*240];
    };
    const marks=[ear,beak,pupil,nose,...eyes].map(cameraPoint);
    const sign=Math.sign(marks[3][0]-cameraPoint(friend)[0]);
    const background=world.background;world.background=new T.Color(0);
    world.overrideMaterial=new T.MeshBasicMaterial({color:0xffffff});
    view(name+'-mask');world.overrideMaterial=null;world.background=background;
    view(name+'-oblique',.75);
    return {marks,sign,depth:box.max.z-box.min.z,parallax:cameraPoint(beak)[0]-marks[1][0]};
 };
 const target=measure('target');
 ear.position.x-=.46;friend.scale.x=-1;
 const failed=measure('offset');
 ear.position.x+=(target.marks[0][0]-failed.marks[0][0])/100;
 if(failed.sign!==target.sign)friend.scale.x*=-1;
 const fixed=measure('fixed');
 return {target,failed,fixed};
}

function materials(){
 const {world,lamp,view}=rig();
 const data=new Uint8Array(64*64*4);
 for(let i=0;i<4096;i++){
    const v=Math.floor(26*Math.cos(i*.72)*Math.sin(i/64*.5));
    data.set([255,56+v,239,255],i*4);
 }
 // Two independent linear data maps. glTF uses G roughness and B metallic.
 function run(label:string,swap:boolean,guard:boolean){
   const orm=data.slice();
   if(swap)for(let j=0;j<orm.length;j+=4)[orm[j+1],orm[j+2]]=[orm[j+2],orm[j+1]];
   const map=new T.DataTexture(orm,64,64);map.needsUpdate=true;
   const objects=[-1,1].map((side,i)=>{
     const o=new T.Mesh(new T.SphereGeometry(1.28,96,64),new T.MeshStandardMaterial({
       color:i?0x748c99:0xf0b367,metalness:i?0:1,roughness:1,roughnessMap:map,metalnessMap:map}));
     o.position.x=side*1.45; world.add(o);return o;
   });
   lamp.position.set(-2,2,5);view(label+'-broad');
   lamp.position.set(-6,.8,.8);view(label+'-rake');
   objects.forEach(o=>world.remove(o));
   // Probe undefined arithmetic directly, before a color transform can hide NaN.
   const probe=new T.Mesh(new T.PlaneGeometry(2,2),new T.ShaderMaterial({
     uniforms:{x:{value:-.3},guard:{value:guard}},
     vertexShader:'void main(){gl_Position=vec4(position.xy,0.,1.);}',
     fragmentShader:'uniform float x;uniform bool guard; void main(){float y=sqrt(guard?max(x,0.):x);gl_FragColor=(isnan(y)||isinf(y))?vec4(1.,0.,0.,1.):vec4(0.,1.,0.,1.);}'
   }));
   world.add(probe);view(label+'-finite');
   const gl=engine.getContext(),pixel=new Uint8Array(4);
   gl.readPixels(4,4,1,1,gl.RGBA,gl.UNSIGNED_BYTE,pixel);world.remove(probe);
   return {rough:orm[1],metal:orm[2],linear:map.colorSpace===T.NoColorSpace,finite:pixel[1]===255};
 }
 const known=run('known',false,true),bad=run('swapped',true,false);
 const exchange=bad.rough===known.metal && bad.metal===known.rough;
 const fixed=run('repaired',!exchange,!bad.finite);
 return {known,bad,fixed};
}
Object.assign(window,{lab:{generate:()=>({emblem:emblem(),materials:materials(),images})}});
