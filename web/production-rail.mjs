/** Play an authored metric rail in a native Three.js camera. Never reinterprets 2D tracks as world motion. */
export function railPlayer(record, {loop=true}={}) {
  const samples=record.samples, fps=record.fps, n=record.frames, dur=record.duration_seconds;
  if(record.schema!=='studio3d.baked-camera.v1'||!Array.isArray(samples)||!Number.isInteger(n)||n<3||
     !Number.isInteger(fps)||fps<1||fps>120||n>72000||samples.length!==n+1||Math.abs(n/fps-dur)>1e-7||
     !(record.sensor_mm>=8&&record.sensor_mm<=100)) throw new TypeError('Invalid baked camera route');
  function vector(p){return Array.isArray(p)&&p.length===3&&p.every(Number.isFinite);}
  for(let i=0;i<=n;i++){
    const q=samples[i];
    if(!q||Math.abs(q.seconds-i/fps)>1e-6||!Number.isFinite(q.seconds)||!vector(q.eye)||!vector(q.aim)||
       !(q.lens_mm>=12&&q.lens_mm<=200))throw new TypeError('Invalid rail sample at '+i);
  }
  for(const p of ['eye','aim'])for(let a=0;a<3;a++)if(Math.abs(samples[0][p][a]-samples[n][p][a])>1e-6)throw new TypeError('Expected closed rail');
  let time=0, playing=false;
  function seek(t){
    if(!Number.isFinite(t))throw new TypeError('Invalid time');
    time=loop?((t%dur)+dur)%dur:Math.max(0,Math.min(dur,t));return time;
  }
  function sample() {
    const f=time*fps,i=Math.min(n-1,Math.floor(f)),s=f-i,a=samples[i],b=samples[i+1];
    const lerp=(x,y)=>x+(y-x)*s;
    const three=(u,v)=>[lerp(u[0],v[0]),lerp(u[2],v[2]),-lerp(u[1],v[1])];
    return {time,eye:three(a.eye,b.eye),aim:three(a.aim,b.aim),lens_mm:lerp(a.lens_mm,b.lens_mm),horizontal_sensor_mm:record.sensor_mm};
  }
  return {
    seek,sample,play(){playing=true},pause(){playing=false},get playing(){return playing},
    advance(dt){if(!Number.isFinite(dt)||dt<0)throw new TypeError('Invalid elapsed time');if(playing){seek(time+dt);if(!loop&&time===dur)playing=false}return sample()},
    apply(camera){const s=sample();if(!(camera.aspect>0))throw new TypeError('Set camera aspect first');
      camera.position.set(...s.eye);camera.lookAt(...s.aim);
      camera.fov=2*Math.atan(s.horizontal_sensor_mm/(2*camera.aspect*s.lens_mm))*180/Math.PI;
      camera.updateProjectionMatrix();return s}
  }
}
