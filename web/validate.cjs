const fs=require('fs'),v=require('gltf-validator');
v.validateBytes(fs.readFileSync(process.argv[2]),{maxIssues:100,writeTimestamp:false}).then(r=>{
  fs.writeFileSync(process.argv[3],JSON.stringify(r,null,2));
}).catch(e=>{console.error(e);process.exitCode=1});
