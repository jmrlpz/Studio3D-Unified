// Serve only the fixed workshop files. Run from the extracted project.
const http=require('node:http'),fs=require('node:fs'),path=require('node:path');
const root=process.cwd();
const required=new Map([['/','web/index.html'],['/gate.glb','gate.glb'],['/.build/app.js','.build/app.js']]);
const srv=http.createServer((req,res)=>{
 const k=req.url;
 let file=required.get(k);
 if(!file&&/^\/node_modules\/three\/(build|examples\/jsm)\/[\w./-]+\.js$/.test(k)&&!k.includes('..'))file=k.slice(1);
 const local=req.headers.host==='127.0.0.1:'+srv.address().port;
 if(!local||!file||!fs.existsSync(file)||fs.realpathSync(file)!==path.resolve(root,file)){
    res.writeHead(404);res.end();return;
 }
 res.setHeader('Content-Type',({'.glb':'model/gltf-binary','.html':'text/html','.js':'text/javascript'})[path.extname(file)]);
 fs.createReadStream(file).pipe(res);
});
srv.listen(0,'127.0.0.1',()=>console.log('http://127.0.0.1:'+srv.address().port+'/'));
