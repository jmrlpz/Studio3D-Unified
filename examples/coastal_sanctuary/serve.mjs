import http from 'node:http';
import {readFile,realpath} from 'node:fs/promises';
import {basename, dirname, join, resolve, sep} from 'node:path';
import {fileURLToPath} from 'node:url';

const [sceneArg,depArg,portArg='0']=process.argv.slice(2);
if(!sceneArg||!depArg)throw Error('usage: node serve.mjs SCENE_DIR THREE_PACKAGE_ROOT [PORT]');
const here=dirname(fileURLToPath(import.meta.url));
const asset=await realpath(sceneArg), dep=await realpath(depArg), port=Number(portArg);
if(!Number.isInteger(port)||port<0||port>65535)throw Error('invalid port');
const routes=new Map([
 ['/rail.mjs',[join(here,'../../web/production-rail.mjs'),'text/javascript; charset=utf-8']],
 ['/water.js',[join(here,'water.js'),'text/javascript; charset=utf-8']],
 ['/',[join(here,'player.html'),'text/html; charset=utf-8']],['/player.js',[join(here,'player.js'),'text/javascript; charset=utf-8']],
 ['/scene.json',[join(asset,'scene.json'),'application/json']],['/Sanctuary.glb',[join(asset,'Sanctuary.glb'),'model/gltf-binary']]
]);
const server=http.createServer(async(req,res)=>{
 try{
  const expected='127.0.0.1:'+server.address().port;
  if(req.headers.host!==expected){res.writeHead(400).end();return;}
  if(!['GET','HEAD'].includes(req.method)){res.writeHead(405).end();return;}
  const path=new URL(req.url,'http://'+expected).pathname;
  let row=routes.get(path);
  if(!row&&/^\/dep\/(?:build|examples\/jsm)\/[A-Za-z0-9_./-]+\.js$/.test(path)&&!path.includes('..')){
   const full=await realpath(resolve(dep,path.slice(5)));
   if(!full.startsWith(dep+sep))throw Error('not under dep root');
   row=[full,'text/javascript; charset=utf-8'];
  }
  if(!row){res.writeHead(404).end();return;}
  const body=await readFile(row[0]);res.writeHead(200,{'Content-Type':row[1],'Cache-Control':'no-store','X-Content-Type-Options':'nosniff','Content-Security-Policy':"default-src 'self'; connect-src 'self' blob:; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; worker-src 'self' blob:;"});
  res.end(req.method==='HEAD'?undefined:body);
 }catch{res.writeHead(404).end();}
});
server.listen(port,'127.0.0.1',()=>console.log('http://127.0.0.1:'+server.address().port+'/'));
process.on('SIGTERM',()=>server.close());
