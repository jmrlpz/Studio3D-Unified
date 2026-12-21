import {readFileSync} from 'node:fs';
import {strict as assert} from 'node:assert';
import {railPlayer} from '../../web/production-rail.mjs';
const rail=JSON.parse(readFileSync(process.argv[2],'utf8')),p=railPlayer(rail),projection={count:0};
const camera={aspect:16/9,position:{set(...v){projection.eye=v}},lookAt(...v){projection.aim=v},
    updateProjectionMatrix(){projection.count++}};
p.play();p.advance(1.25);p.pause();p.advance(2);assert.equal(p.sample().time,1.25);
const raw=rail.samples[30];p.apply(camera);assert.deepEqual(projection.eye,[raw.eye[0],raw.eye[2],-raw.eye[1]]);
for(let i=0;i<rail.frames;i++){
  p.seek(i/rail.fps);p.apply(camera);
  const r=rail.samples[i];assert.ok(Math.hypot(projection.eye[0]-r.eye[0],projection.eye[1]-r.eye[2],projection.eye[2]+r.eye[1])<1e-7);
  assert.ok(Math.abs(Math.tan(camera.fov*Math.PI/360)*camera.aspect-r.lens_mm**-1*rail.sensor_mm*.5)<1e-9);
}
p.seek(rail.duration_seconds);assert.equal(p.sample().time,0);
assert.throws(()=>p.advance(-1));const open=railPlayer(rail,{loop:false});open.play();open.advance(99);assert.equal(open.playing,false);assert.equal(open.sample().time,rail.duration_seconds);
console.log(JSON.stringify({samples:rail.frames,checks:['mapped position','lens and aspect','play','pause','scrub','loop','stop at end','invalid delta'],scope:'numeric adapter, not a browser/GPU render'}));
