// Fresh planar tabletop contact fixture, using only the installed Rapier runtime.
import {createRequire} from 'node:module';
import {resolve} from 'node:path';
import {writeFileSync} from 'node:fs';
import {performance} from 'node:perf_hooks';

const [out, provisioned, mode]=process.argv.slice(2);
const require=createRequire(resolve(provisioned,'package.json'));
const R=require('@dimforge/rapier3d-compat');
const init=performance.now();
await R.init();
const initMs=performance.now()-init;

const canSleep=mode==="sleep";
const hz=120, dt=1/hz;
const initialX=[-.65,.12], radii=[.17,.19], heights=[.07,.055], m=[1,1.5], initialSpeed=1.6;
function shot() {
  const w=new R.World({x:0,y:-9.81,z:0});
  try {
    w.timestep=dt;
    w.createCollider(R.ColliderDesc.cuboid(3,.045,2).setTranslation(0,-.045,0).setFriction(0));
    const body=initialX.map((x,i)=>{
      const h=heights[i];
      const b=w.createRigidBody(R.RigidBodyDesc.dynamic().setTranslation(x,h,0)
        .setLinvel(i===0?initialSpeed:0,0,0).setCanSleep(canSleep).enabledTranslations(true,false,false).lockRotations());
      const c=w.createCollider(R.ColliderDesc.cylinder(h,radii[i]).setMass(m[i])
        .setFriction(0).setRestitution(.64),b);
      return {b,c};
    });
    let hit=null;
    const rows=[];
    for (let tick=0;tick<=155;tick++) {
      if (tick>0) w.step();
      w.contactPair(body[0].c,body[1].c,manifold=>{
        if(hit===null&&manifold.numSolverContacts()>0) hit=tick;
      });
      const p=body.map(({b})=>b.translation());
      const v=body.map(({b})=>b.linvel().x);
      rows.push({tick,blender_xyz:p.map(o=>[o.x,-o.z,o.y]),vx:v,
        gap_m:p[1].x-p[0].x-radii[0]-radii[1]});
    }
    return {hit,rows};
  } finally {w.free()}
}
const t=performance.now();
const trace=shot();
const replay=shot();
const elapsed=performance.now()-t;
const ref=(initialX[1]-initialX[0]-radii[0]-radii[1])/initialSpeed;
const momentumError=Math.max(...trace.rows.map(o=>Math.abs(o.vx[0]+1.5*o.vx[1]-initialSpeed)));
const latency=trace.rows.find(o=>o.vx[1]>.05)?.tick??-1;
const minGap=Math.min(...trace.rows.map(o=>o.gap_m));
const predictedImpact=[(m[0]-.64*m[1])*initialSpeed/(m[0]+m[1]),1.64*m[0]*initialSpeed/(m[0]+m[1])];
const impactVelocityError=latency<0?null:Math.max(...predictedImpact.map((v,i)=>Math.abs(v-trace.rows[latency].vx[i])));
const tests={impact_velocity:impactVelocityError!==null&&impactVelocityError<.015,fixed_step_replay:JSON.stringify(trace)===JSON.stringify(replay),
  appropriate_contact:trace.hit!==null&&Math.abs(trace.hit*dt-ref)<=2*dt,
  transfer_observed:latency>=0&&Math.abs(latency-trace.hit)<=2,
  gap_bound:minGap>-.025,momentum_bound:momentumError<.004};
writeFileSync(out,JSON.stringify({version:R.version(),node:process.version,hz,radii,heights,m,
  can_sleep:canSleep, predicted_postimpact_vx_m_s:predictedImpact, impact_velocity_max_error_m_s:impactVelocityError, reference_contact_s:ref,observed_contact_s:trace.hit===null?null:trace.hit*dt,
  transfer_tick:latency,momentum_error_kg_m_s:momentumError,minimum_gap_m:minGap,init_ms:initMs,
  two_replay_ms:elapsed,tests,trace},null,2)+'\n');
console.log(JSON.stringify({tests,tick:trace.hit,transfer_tick:latency,momentumError,minGap}));
if(!Object.values(tests).every(Boolean))process.exitCode=1;
