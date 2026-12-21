import * as T from 'three';

type Position={x:number,y:number,z:number};
type State=Position & {lit:boolean,paused:boolean};
type Point=[number,number];

export function expedition(scene:T.Scene, state:State, walkable:(x:number,z:number,y:number)=>number|null) {
 const slots:Point[]=[[-1.2,2.5],[1.2,1.7]];
 const saveKey='studio3d.meridian.crossing.v1';
 const colors=[0xf69231,0x54edfb];
 const gems=slots.map(([x,z],i)=>{
    const gem=new T.Mesh(new T.OctahedronGeometry(.14),
       new T.MeshStandardMaterial({color:colors[i],emissive:colors[i],emissiveIntensity:1.65,roughness:.24}));
    gem.position.set(x,1.34,z);
    const glow=new T.PointLight(colors[i],2,1.8);
    gem.add(glow); scene.add(gem);
    return gem;
 });
 const mist=new T.FogExp2(0x587787,.061);
 scene.fog=mist;
 scene.background=new T.Color(0x829aa1);
 const path=new T.Line(new T.BufferGeometry(),new T.LineBasicMaterial({color:0xffd083}));
 scene.add(path);
 const flags={inventory:0,complete:false,hint:false,message:'',weather:true};
 const targets=()=>flags.inventory!==3?slots[(flags.inventory&1)?1:0]:state.lit?[0,-4]:[0,-1.6];
 function updateRoute(){
    path.visible=false;
    if(!flags.hint||flags.complete)return;
    const [tx,tz]=targets();
    type Node=Position&{parent?:Node};
    const queue:Node[]=[{x:state.x,y:state.y,z:state.z}];
    const seen=new Set<string>();
    for(let i=0;i<queue.length&&i<2100;i++){
       const n=queue[i];
       if(Math.hypot(n.x-tx,n.z-tz)<.19){
          const points:T.Vector3[]=[];
          for(let p:Node|undefined=n;p;p=p.parent)points.push(new T.Vector3(p.x,p.y+.39,p.z));
          path.geometry.dispose();path.geometry=new T.BufferGeometry().setFromPoints(points);
          path.visible=true;return;
       }
       for(const [dx,dz] of [[0,-.2],[.2,0],[-.2,0],[0,.2]]){
          const x=n.x+dx,z=n.z+dz,k=Math.round(x*10)+','+Math.round(z*10);
          if(seen.has(k))continue;
          if(walkable(n.x+dx/2,n.z+dz/2,n.y)===null)continue;
          const y=walkable(x,z,n.y);
          if(y!==null){seen.add(k);queue.push({x,z,y,parent:n});}
       }
    }
    flags.message='Route blocked';
 }
 function sync(){
    gems.forEach((gem,i)=>{gem.visible=!(flags.inventory&(1<<i))});
    mist.density=flags.weather?(state.lit?.027:.061):.002;
    updateRoute();
 }
 function moved(){
    flags.message='';
    slots.forEach(([x,z],i)=>{if(Math.hypot(state.x-x,state.z-z)<.32)flags.inventory|=1<<i});
    flags.complete ||= state.lit&&state.z<=-3.9;
    sync();
 }
 function key(k:string){
    flags.message='';
    if(k==='r'){flags.inventory=0;flags.complete=false}
    if(k==='h')flags.hint=!flags.hint;
    if(k==='f')flags.weather=!flags.weather;
    if(k==='e'){
       if(flags.inventory!==3)flags.message='Recover both shards first';
       else if(Math.hypot(state.x,state.z+1.65)<1.1)state.lit=true;
       else flags.message='Move closer to the beacon';
    }
    if(k==='k'||k==='l'){
       try{
          if(k==='k'){
             localStorage.setItem(saveKey,JSON.stringify([1,state.x,state.z,flags.inventory,state.lit,flags.complete,flags.weather]));
             flags.message='Crossing saved';
          }else{
             const [v,x,z,bits,lit,won,weather]=JSON.parse(localStorage.getItem(saveKey)||'null');
             const y=walkable(x,z,0);
             if(v!==1||!Number.isFinite(x)||!Number.isFinite(z)||y===null||![0,1,2,3].includes(bits)||
                [lit,won,weather].some(b=>typeof b!=='boolean')||(lit&&bits!==3)||(won&&!lit))throw Error();
             Object.assign(state,{x,y,z,lit});Object.assign(flags,{inventory:bits,complete:won,weather,message:'Crossing restored'});
          }
       }catch{flags.message='Save unavailable'}
    }
    sync();
 }
 function display(){
    return flags.message|| (flags.complete?'Crossing complete':flags.inventory!==3?
      'Recover both shards · '+(Number(!!(flags.inventory&1))+Number(!!(flags.inventory&2)))+'/2':
      state.lit?'Cross the far bank':'Ignite the beacon under the arch');
 }
 sync();
 return {flags,path,key,moved,display};
}
