import {chromium, type Page} from 'playwright';
import {readFileSync,writeFileSync,existsSync,mkdirSync} from 'node:fs';
import {resolve,join} from 'node:path';
import {createRequire} from 'node:module';
const validator=createRequire(import.meta.url)('gltf-validator');
declare global {interface Window {lab:any}}
const [dir,mode='verify']=process.argv.slice(2);
const target=resolve(dir);
const save=(name:string,data:unknown)=>writeFileSync(join(target,name+'.json'),JSON.stringify(data,null,2));
const png=(name:string,data:string)=>writeFileSync(join(target,name+'.png'),Buffer.from(data.split(',')[1],'base64'));
const chrome=process.env.STUDIO3D_CHROME||[chromium.executablePath(),
 'C:/Program Files/Google/Chrome/Application/chrome.exe',
 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe','/usr/bin/chromium'].find(p=>existsSync(p));
const browser=await chromium.launch({executablePath:chrome,headless:true,args:['--disable-background-networking','--disable-component-update','--no-first-run']});
try {
 const page=await browser.newPage({viewport:{width:960,height:540},deviceScaleFactor:1,serviceWorkers:'block'});
 const errors:string[]=[],logs:string[]=[];
 page.on('pageerror',e=>errors.push(e.message.slice(0,300)));
 page.on('console',m=>{if(m.type()==='error')errors.push(m.text().slice(0,300));else if(logs.length<20)logs.push(m.text().slice(0,300))});
 let broken=false;
 const asset=()=>readFileSync(join(target,'gate.glb'));
 const live=process.env.STUDIO3D_PLAY_ORIGIN;
 if(live && (!/^http:\/\/127\.0\.0\.1:\d+\/$/.test(live)||mode!=='quest'))throw Error('Expected loopback quest origin');
 await page.route('**/*',r=>{
   if(live)return r.request().url().startsWith(live)?r.continue():r.abort();
   const url=new URL(r.request().url()), path=url.pathname;
   if(url.origin!=='http://studio.test')return r.abort();
   if(path==='/gate.glb')return r.fulfill({body:broken?Buffer.from('broken'):asset(),contentType:'model/gltf-binary'});
   if(path==='/')return r.fulfill({path:'web/index.html',contentType:'text/html'});
   if(path==='/fixture')return r.fulfill({body:'<!doctype html><style>body{margin:0}</style><script type="importmap">{"imports":{"three":"/node_modules/three/build/three.module.js"}}</script><script type="module" src="/.build/fixtures.js"></script>',contentType:'text/html'});
   if(/^\/(node_modules\/three\/(build|examples\/jsm)|\.build)\/[\w./-]+\.js$/.test(path)&&!path.includes('..'))
      return r.fulfill({path:path.slice(1),contentType:'text/javascript'});
   return r.fulfill({status:404});
 });
 const open=async(suffix='')=>{
    await page.goto((live||'http://studio.test/')+'?test'+suffix);
    await page.waitForFunction(()=>!!window.lab,undefined,{timeout:15000});
 };
 if(mode==='doctor'){
    await page.goto('about:blank');
    const renderer=await page.evaluate(()=>{const g=document.createElement('canvas').getContext('webgl2');const e=g?.getExtension('WEBGL_debug_renderer_info');return e?g?.getParameter(e.UNMASKED_RENDERER_WEBGL):null});
    console.log(JSON.stringify({version:browser.version(),renderer}));
 }else if(mode==='fixtures'){
    await page.goto('http://studio.test/fixture');
    await page.waitForFunction(()=>!!window.lab,undefined,{timeout:9000});
    const results=await page.evaluate(()=>window.lab.generate());
    for(const [name,data] of Object.entries(results.images))png(name,data as string);
    save('observations',{...results,images:undefined,errors,logs});
 }else if(mode==='quest'){
    await open('&quest');
    await page.evaluate(()=>{document.querySelector('aside')!.hidden=false});
    const press=async(k:string,n=1)=>{for(let i=0;i<n;i++)await page.keyboard.press(k)};
    const measure=()=>page.evaluate(()=>{const {quest,state,walk}=window.lab;walk();return {...quest.flags,...state,route:quest.path.visible}});
    const snap=async(name:string)=>{await measure();await page.screenshot({path:join(target,name+'.png')})};
    await press('h');const first=await measure();await snap('start');
    await press('e');const refused=await measure();
    await press('a',12);await press('w',18);const one=await measure();
    await press('k');await press('r');const reset=await measure();await press('l');const loaded=await measure();
    await press('d',24);await press('w',8);const two=await measure();await snap('second');
    await press('a',12);await press('w',31);await press('e');const ignition=await measure();
    await press('p');await press('w',3);const frozen=await measure();await press('p');
    await press('f');await press('w',26);const win=await measure();await snap('win');
    await page.evaluate(()=>localStorage.setItem('studio3d.meridian.crossing.v1','[1,999,999,3,true,true,false]'));
    await press('l');const invalid=await measure();
    const checks={hint:first.route,locked:!refused.lit&&refused.message.includes('both'),pickup:one.inventory===1,
       resume:reset.inventory===0&&loaded.inventory===1&&loaded.x===one.x&&loaded.z===one.z,
       collect:two.inventory===3,light:ignition.lit,pause:frozen.z===ignition.z,weather:!win.weather,
       win:win.complete&&win.blocked===0,invalid:invalid.message==='Save unavailable'&&invalid.x===win.x};
    save('quest',{checks,first,refused,one,reset,loaded,two,ignition,frozen,win,invalid,errors});
    if(!Object.values(checks).every(Boolean))throw Error('Quest checks failed');
 }else if(mode==='motion'||mode==='coast'){
    await open(mode==='coast'?'&coast':'');
    await page.setViewportSize({width:640,height:360});
    await page.waitForFunction(()=>window.lab.size()[0]===640);
    mkdirSync(join(target,'frames'),{recursive:true});
    const poses=[];
    for(let i=0;i<48;i++){
       const [pose,picture]=await page.evaluate(i=>window.lab.frame(i),i<32?i*2:120+2*(i-32));
       poses.push(pose);png('frames/frame-'+String(i).padStart(4,'0'),picture);
    }
    save('motion',{poses,errors});
 }else if(mode==='film'){
    await open();
    mkdirSync(join(target,'frames'),{recursive:true});
    const poses=[];
    for(let i=0;i<=180;i++){
       const [pose,picture]=await page.evaluate(i=>window.lab.frame(i),i);
       poses.push(pose);png(i===180?'virtual':'frames/'+String(i).padStart(3,'0'),picture);
    }
    save('poses',{poses,errors,logs});
 }else if(mode==='timing'||mode==='coast-timing'){
    await open(mode==='coast-timing'?'&coast':'');
    const runs=[];
    for(let i=0;i<3;i++){
       const ms:number[]=await page.evaluate(()=>window.lab.timed(120));
       const sorted=[...ms].sort((a,b)=>a-b),q=(x:number)=>sorted[Math.ceil(x*sorted.length)-1];
       runs.push({ms,p50:q(.5),p95:q(.95),p99:q(.99),over25:ms.filter(x=>x>25).length});
    }
    save('timing',{runs,errors,gpu:await page.evaluate(()=>window.lab.gpu),browser:browser.version()});
 }else{
    const result=await validator.validateBytes(asset(),{maxIssues:500,writeTimestamp:false});
    save('validation',result);
    if(result.issues.numErrors)throw Error('Invalid GLB');
    await open();
    const base=await page.evaluate(()=>{const {gpu,slabs,profile,revision}=window.lab;return {gpu,slabs,profile,revision}});
    for(const view of ['hero','side','joint']){
       for(const pass of view==='hero'?['beauty','profile','wire','normal','depth']:view==='side'?['beauty','profile']:['beauty']){
          png(view+'-'+pass,await page.evaluate(([v,p])=>window.lab.capture(v,p),[view,pass]));
       }
    }
    png('repeat',await page.evaluate(()=>window.lab.capture('hero','beauty')));
    const state=()=>page.evaluate(()=>({...window.lab.state}));
    const go=async(k:string,n=1)=>{for(let i=0;i<n;i++)await page.keyboard.press(k)};
    await go('w',43);await go('a',17);
    const collision=await state();
    await go('r');await go('w',38);await go('p');const before=await state();await go('w',3);
    await page.setViewportSize({width:720,height:420});
    await page.waitForFunction(()=>window.lab.size()[0]===720);
    const pause=await state();await go('p');await go('w',6);await go('e');
    await page.evaluate(()=>window.lab.walk());
    const beacon=await state();
    await page.screenshot({path:join(target,'walk.png')});
    await go('w',37);const end=await state();
    const assertions={wall:collision.blocked>0&&collision.x<-.5,pause:pause.paused&&before.z===pause.z,
       resize:(await page.evaluate(()=>window.lab.size()[1]))===420,interact:beacon.lit,route:end.z< -3.6&&!end.paused&&end.blocked===0};
    const proof={...base,assertions,before,pause,beacon,end,collision,browser:browser.version(),errors:[...errors],logs:[...logs]};
    save('browser',proof);
    if(mode==='negative'){
       await open('&stuck');await go('w',44);await go('e');
       const stuck=await state();
       broken=true;
       const failure=page.waitForEvent('pageerror',{timeout:8000});
       await page.goto('http://studio.test/?test&broken');
       const error=await failure;
       save('negative',{stuck,broken:{error:error.message.slice(0,200),ready:await page.evaluate(()=>!!window.lab)}});
    }
 }
 if(errors.length&&mode!=='negative'&&mode!=='doctor')throw Error(errors.join(' ').slice(0,500));
} catch(e){console.error(e);throw e}
finally{await browser.close()}
