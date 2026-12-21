import assert from 'node:assert/strict';
import {spawn} from 'node:child_process';
import {once} from 'node:events';
import {readFileSync,mkdirSync,writeFileSync,existsSync} from 'node:fs';
import {createRequire} from 'node:module';
import {join,resolve} from 'node:path';
import {fileURLToPath} from 'node:url';

const [sceneArg,depsArg,output]=process.argv.slice(2);
if(!sceneArg||!depsArg||!output)throw Error('usage: node qa.mjs SCENE_DIR NODE_MODULES_DIR OUTPUT');
const scene=resolve(sceneArg),deps=resolve(depsArg),out=resolve(output);
if(existsSync(out))throw Error('Choose a fresh evidence folder');
mkdirSync(out,{recursive:true});
const record=JSON.parse(readFileSync(join(scene,'scene.json'),'utf8'));
const require=createRequire(join(deps,'studio3d-qa.cjs'));
const {chromium}=require('playwright');
const gltf=require('gltf-validator');
const g=await gltf.validateBytes(new Uint8Array(readFileSync(join(scene,'Sanctuary.glb'))),{maxIssues:30});
assert.equal(g.issues.numErrors,0);
const proc=spawn(process.execPath,[fileURLToPath(new URL('./serve.mjs',import.meta.url)),scene,join(deps,'three')],{windowsHide:true,stdio:['ignore','pipe','pipe']});
let browser;
try{
 const url=await new Promise((resolve,reject)=>{
  const timer=setTimeout(()=>reject(Error('localhost startup timed out')),5000);
  proc.once('error',e=>{clearTimeout(timer);reject(e)});
  proc.once('exit',s=>{clearTimeout(timer);reject(Error('server exited '+s))});
  proc.stdout.once('data',c=>{clearTimeout(timer);resolve(c.toString().trim());});
 });
 const browserPath=process.env.STUDIO3D_CHROME||[chromium.executablePath(),
    'C:/Program Files/Google/Chrome/Application/chrome.exe',
    'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe','/usr/bin/chromium'].find(existsSync);
 browser=await chromium.launch({executablePath:browserPath,headless:true,args:['--disable-background-networking','--disable-component-update','--no-first-run']});
 const page=await browser.newPage({viewport:{width:1280,height:720},deviceScaleFactor:1,serviceWorkers:'block'});
 const errors=[],external=[];
 page.on('pageerror',e=>errors.push(e.message));page.on('console',m=>{if(m.type()==='error')errors.push(m.text());});
 await page.route('**/*',r=>{
   if(new URL(r.request().url()).origin===new URL(url).origin)return r.continue();
   external.push(new URL(r.request().url()).origin);return r.abort();
 });
 await page.goto(url+'?qa',{waitUntil:'networkidle'});
 await page.waitForFunction(()=>!!window.sanctuaryQA);
 const coast=await page.evaluate(()=>window.sanctuaryQA.state());
 if(process.argv.includes('--capture')){
   await page.setViewportSize({width:960,height:540});
   await page.waitForFunction(()=>document.querySelector('canvas').width===960&&document.querySelector('canvas').height===540);
   mkdirSync(join(out,'frames'));
   const frames=Math.min(240,record.camera_rail.frames);
   for(let i=0;i<frames;i++){
     const png=await page.evaluate(i=>window.sanctuaryQA.frame(i),i);
     writeFileSync(join(out,'frames','frame-'+String(i).padStart(4,'0')+'.png'),Buffer.from(png.split(',')[1],'base64'));
   }
   assert.deepEqual(errors,[]);assert.deepEqual(external,[]);
   writeFileSync(join(out,'capture.json'),JSON.stringify({frames,railFrames:record.camera_rail.frames,fps:record.fps,scene:record.artifacts,errors,external}));
   console.log('Captured '+frames);
 }else{
 assert.equal(coast.water,1,JSON.stringify(coast));
 assert(coast.phase>0);
 await page.locator('#pause').click();
 const fixed=await page.evaluate(()=>window.sanctuaryQA.state().phase);
 await page.waitForTimeout(200);
 assert.equal(await page.evaluate(()=>window.sanctuaryQA.state().phase),fixed);
 await page.locator('#pause').click();
 const leads=await page.evaluate(()=>{
   const q=window.sanctuaryQA;q.reset();q.move(1.18,0);q.move(0,7.1);const blocked=q.state();
   q.reset();q.move(0,8.15);const inside=q.state();q.move(9,0);const wall=q.state();q.saveWalk();
   q.reset();const loaded=q.loadWalk();const resumed=q.state();
   return {blocked,inside,wall,loaded,resumed};
 });
 assert(leads.blocked.y<0&&leads.blocked.blocked>0);
 assert(leads.inside.y>1&&leads.inside.entered);
 assert(leads.wall.x<2.26&&leads.wall.blocked>0);
 assert(leads.loaded&&leads.resumed.x===leads.wall.x&&leads.resumed.y===leads.wall.y);
 await page.keyboard.down('KeyW');await page.waitForTimeout(480);await page.keyboard.up('KeyW');
 assert((await page.evaluate(()=>window.sanctuaryQA.state())).y>leads.resumed.y+.15);
 await page.evaluate(()=>window.sanctuaryQA.reset());
 await page.keyboard.press('KeyE');
 assert.equal((await page.evaluate(()=>window.sanctuaryQA.state())).lit,false);
 await page.evaluate(()=>window.sanctuaryQA.move(0,10.8));
 await page.keyboard.press('KeyE');
 const visit=await page.evaluate(()=>{
   const q=window.sanctuaryQA,before=q.state();q.saveWalk();q.reset();
   const ok=q.loadWalk(),after=q.state();
   const refused=['{',JSON.stringify({version:1,x:999,y:0,yaw:0,pitch:0,lit:false,entered:false})].map(t=>{
      localStorage.setItem(q.saveKey,t);return !q.loadWalk()&&JSON.stringify(q.state())===JSON.stringify(after)
   });
   return {before,ok,after,refused};
 });
 assert(visit.before.lit&&visit.before.elevation>.55&&visit.ok&&visit.after.lit&&visit.refused.every(Boolean),JSON.stringify(visit));
 await page.screenshot({path:join(out,'vigil.png')});
 await page.evaluate(()=>window.sanctuaryQA.move(0,-10));
 assert((await page.locator('#status').textContent()).includes('complete'));
 await page.locator('#quality').selectOption('fast');
 const fast=await page.evaluate(()=>document.querySelector('canvas').width);
 await page.locator('#quality').selectOption('high');
 const high=await page.evaluate(()=>document.querySelector('canvas').width);
 assert(fast<high);
 for(const id of ['shore','threshold','rear','player','promontory','surf','survey','masonry'].filter(x=>x in record.camera_controls)){
  await page.evaluate(id=>{window.sanctuaryQA.view(id);document.querySelector('aside').hidden=true;},id);
  await page.waitForTimeout(250);
  await page.screenshot({path:join(out,id+'-live.png')});
 }
 await page.evaluate(()=>{document.querySelector('aside').hidden=false;});
 await page.locator('#tour').click();
 const sample=async()=>page.evaluate(async()=>{
   const q=window.sanctuaryQA;
   const frames=async n=>{for(let i=0;i<n;i++)await new Promise(requestAnimationFrame)};
   await frames(45);q.clearProfile();await frames(180);return q.profile();
 });
 const detail=await sample();
 await page.screenshot({path:join(out,'tour-live.png')});
 await page.locator('#quality').selectOption('fast');
 const fastProfile=await sample();
 const profile={...detail,fast:fastProfile,quality:'high',warmup:45,browser:browser.version(),three:JSON.parse(readFileSync(join(deps,'three/package.json'),'utf8')).version};
 assert(profile.sample_count>30);
 assert.deepEqual(errors,[]);assert.deepEqual(external,[]);
 writeFileSync(join(out,'browser.json'),JSON.stringify({scene,checks:leads,visit,profile,quality:{fast,high},errors,external,glb:{errors:g.issues.numErrors,warnings:g.issues.numWarnings}},null,2));
 console.log(JSON.stringify({verified:true,profile,geometry:g.issues.numErrors}));
 }
} finally{
 if(browser)await browser.close();
 if(proc.exitCode===null){proc.kill();await once(proc,'exit');}
}
