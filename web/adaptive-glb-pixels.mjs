/** Reproducible Chromium smoke against a fixed localhost-only GLB fixture. */
import {createServer} from 'node:http';
import {createHash} from 'node:crypto';
import {readFileSync} from 'node:fs';
import {createRequire} from 'node:module';
const require=createRequire(import.meta.url);
const [base,candidate,baseHash,candidateHash]=process.argv.slice(2);
const hash=bytes=>createHash('sha256').update(bytes).digest('hex');
const imports={
  three:'/three.module.js','three/addons/loaders/GLTFLoader.js':'/loaders/GLTFLoader.js',
};
const html='<!doctype html><link rel="icon" href="data:,"><title>Studio3D GLB pixel proof</title>'
  +'<script type="importmap">'+JSON.stringify({imports})+'</script><canvas aria-label="GLB review"></canvas>';
let server,browser;
try {
  const a=readFileSync(base),b=readFileSync(candidate);
  if(a.length>16*1024*1024 || b.length>16*1024*1024 || hash(a)!==baseHash || hash(b)!==candidateHash)
    throw Error('GLB sources changed after local validation');
  const paths=new Map([
    ['/view.mjs', new URL('./adaptive-glb-view.mjs',import.meta.url)],
    ['/three.module.js',require.resolve('three').replace(/three\.cjs$/,'three.module.js')],
    ['/three.core.js',require.resolve('three').replace(/three\.cjs$/,'three.core.js')],
    ['/loaders/GLTFLoader.js',require.resolve('three/addons/loaders/GLTFLoader.js')],
    ...['BufferGeometryUtils','SkeletonUtils'].map(name=>[
      '/utils/'+name+'.js',require.resolve('three/addons/utils/'+name+'.js')
    ]),
  ]);
  const assets=new Map([
    ['/',[html,'text/html']],
    ['/baseline.glb',[a,'model/gltf-binary']],
    ['/candidate.glb',[b,'model/gltf-binary']],
    ...Array.from(paths,([url,path])=>[url,[readFileSync(path),'text/javascript']]),
  ]);
  server=createServer((req,res)=>{
    const item=assets.get(req.url);
    if(req.headers.host!=='127.0.0.1:'+server.address().port || req.method!=='GET' || !item) {
      res.writeHead(404);res.end();return;
    }
    res.setHeader('Content-Type',item[1]);res.setHeader('Cache-Control','no-store');res.end(item[0]);
  });
  await new Promise((resolve,reject)=>{
    server.once('error',reject);server.listen(0,'127.0.0.1',resolve);
  });
  const origin='http://127.0.0.1:'+server.address().port;
  const {chromium}=await import('playwright');
  browser=await chromium.launch({executablePath:process.env.STUDIO3D_CHROME || undefined,headless:true,
    timeout:4500,args:['--disable-background-networking','--disable-component-update','--no-first-run','--use-angle=swiftshader','--enable-unsafe-swiftshader']});
  const page=await browser.newPage({viewport:{width:256,height:192},serviceWorkers:'block'});
  const errors=[];
  page.on('pageerror',e=>errors.push(e.message));
  page.on('console',m=>{if(m.type()==='error') errors.push(m.text());});
  await page.route('**/*',route=>new URL(route.request().url()).origin===origin?route.continue():route.abort());
  await page.goto(origin+'/',{timeout:4500});
  const result=await page.evaluate(async ()=>(await import('/view.mjs')).verifySwap());
  if(errors.length) throw Error('Browser console reported an error');
  console.log(JSON.stringify({result:{...result,browser_version:browser.version(),transport:'served localhost (fixed routes)'}}));
} catch(e) {
  const message=String(e.message).split('\n')[0];
  const safe=/^GLB sources changed|^Browser console|^Fresh candidate|^Protected camera|^Invalid or blank|^WebGL2 unavailable/.test(message);
  console.log(JSON.stringify({failure:safe?message:
    /not found|doesn.t exist/i.test(e.message)?'Local Chromium unavailable':'Local served browser capture failed'}));
} finally {
  try { await browser?.close(); } finally { if(server?.listening) server.close(); }
}
