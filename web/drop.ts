import R from '@dimforge/rapier3d-compat';
import {writeFileSync} from 'node:fs';
import {join} from 'node:path';
await R.init();
function drop(height:number,gravity:number,velocity:number,ccd:boolean){
 const world=new R.World({x:0,y:-gravity,z:0});
 const dt=1/120,r=.12;
 world.timestep=dt;
 const ground=world.createCollider(R.ColliderDesc.cuboid(2,.02,2).setTranslation(0,-.02,0));
 const body=world.createRigidBody(R.RigidBodyDesc.dynamic().setTranslation(0,height+r,0)
     .setCcdEnabled(ccd).setLinvel(0,velocity,0).setLinearDamping(0));
 const ball=world.createCollider(R.ColliderDesc.ball(r).setMass(1).setRestitution(0),body);
 body.setSoftCcdPrediction(0);
 body.enableCcd(ccd);
 world.maxCcdSubsteps=ccd?4:0;
 let first:number|null=null,lowest=height;
 const trace=[];
 for(let step=1;step<=165;step++){
   world.step();
   const clearance=body.translation().y-r;
   lowest=Math.min(lowest,clearance);
   world.contactPair(ground,ball,m=>{if(first===null&&m.numSolverContacts()>0)first=step});
   trace.push(clearance);
 }
 world.free();
 return {height,gravity,velocity,ccd,first,lowest,trace,dt};
}
const trial=(g:number)=>drop(4.905,g,0,false);
const good=trial(9.81),bad=trial(6.5),repeat=trial(9.81);
const fast=(ccd:boolean)=>drop(1.1,9.81,-420,ccd);
const off=fast(false),on=fast(true);
const seconds=Math.sqrt(2*good.height/good.gravity);
const fall=(d:typeof good)=>d.first!==null&&Math.abs(d.first*d.dt-seconds)<=2*d.dt+1e-8;
// Test state restoration, including a contact reached after the checkpoint.
function resumeDrop(){
 const world = new R.World({x:0,y:-9.81,z:0});
 world.timestep=1/120;
 world.createCollider(R.ColliderDesc.cuboid(2,.03,2));
 const body=world.createRigidBody(R.RigidBodyDesc.dynamic().setTranslation(0,.5,0));
 world.createCollider(R.ColliderDesc.ball(.1).setMass(1).setRestitution(.3),body);
 for(let i=0;i<24;i++)world.step();
 const bytes=world.takeSnapshot();
 const replay=R.World.restoreSnapshot(bytes);
 try{
   const copy=replay.getRigidBody(body.handle);
   let bounced=false;
   for(let i=0;i<100;i++){
     world.step();replay.step();
     if(body.translation().y!==copy.translation().y||body.linvel().y!==copy.linvel().y)return false;
     if(body.linvel().y>0)bounced=true;
   }
   return bounced;
 }finally{replay.free();world.free();}
}
const tests={snapshot:resumeDrop(),gravity:!fall(bad)&&fall(good),contact:good.lowest>-.04,
   repeat:JSON.stringify(good)===JSON.stringify(repeat),tunneling:off.lowest<-.4&&on.lowest>-.1&&on.first!==null};
writeFileSync(join(process.argv[2],'drop.json'),JSON.stringify({version:R.version(),seconds,tests,good,bad,repeat,on,off}));
console.log(JSON.stringify({tests,first:good.first,lowest:good.lowest,ccd:on.lowest}));
if(!Object.values(tests).every(Boolean))process.exitCode=1;
