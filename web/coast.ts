import * as T from 'three';
import {Reflector} from 'three/addons/objects/Reflector.js';

// Low cliffs and distant ridges share a seeded, world-space elevation field.
function noise(x:number,z:number):number {
 const i=Math.floor(x),k=Math.floor(z);
 const smooth=(t:number)=>t*t*(3-2*t);
 const value=(a:number,b:number)=>{const n=Math.sin(a*53.27+b*93.37)*43758.5453;return n-Math.floor(n)};
 const row=(v:number)=>T.MathUtils.lerp(value(i,v),value(i+1,v),smooth(x-i));
 return T.MathUtils.lerp(row(k),row(k+1),smooth(z-k));
}

export function coast(scene:T.Scene,model:T.Object3D){
 model.traverse(o=>{if(/^(Water|Spire|Glint)/.test(o.name))o.visible=false});
 const low=(navigator.hardwareConcurrency||4)<=4;
 const land=new T.PlaneGeometry(112,58,low?160:320,low?90:180);
 land.rotateX(-Math.PI/2);land.translate(0,0,-30);
 const pos=land.getAttribute('position'),color=[];
 for(let i=0;i<pos.count;i++){
    const x=pos.getX(i),z=pos.getZ(i),d=-z;
    const bend=x+2.1*Math.sin(.24*z)+3*noise(x*.12,z*.12);
    const shore=Math.abs(bend)-Math.max(3,12-.3*d);
    const rough=noise(x*.24,z*.45)-.5;
    const crag=noise(x*1.7,z*2.2)-.5;
    const mass=Math.min(1,Math.max(0,(shore+rough*4)*.23))*Math.min(1,Math.max(0,(d-5)/8));
    const y=-2.1+mass*(2.4+(.1*d+4.5)*noise(x*.075,z*.125)**1.3+rough*2.1+crag*.65)+
            Math.max(0,d-40)*.45*(.6+noise(x*.12,z*.21));
    pos.setY(i,y);
    const c=new T.Color(y<-.48?0x374447:y>1.5&&rough<.03?0x586748:0x716351);
    c.multiplyScalar(.77+.38*noise(.77*x,1.37*z)+.28*crag);
    color.push(c.r,c.g,c.b);
 }
 land.setAttribute('color',new T.Float32BufferAttribute(color,3));land.computeVertexNormals();
 const hills=new T.Mesh(land,new T.MeshStandardMaterial({vertexColors:true,roughness:.94}));
 hills.name='Tidal headlands';hills.receiveShadow=true;scene.add(hills);
 const time={value:0},density={value:.04};
 const sky=`
 vec3 palette(vec3 v){
   vec3 sun=normalize(vec3(-.29,.18,-1.));
   vec3 horizon=vec3(1.12,.75,.45);
   vec3 blue=vec3(.135,.345,.59);
   float h=clamp(v.y,0.,1.);
   float a=max(0.,dot(v,sun));
   return mix(horizon,blue,1.-exp(-h*4.8))+vec3(1.,.58,.27)*(1.4*pow(a,45.)+6.*smoothstep(.99965,.99985,a));
 }`;
 const dome=new T.Mesh(new T.SphereGeometry(88,48,24),new T.ShaderMaterial({
    side:T.BackSide,depthWrite:false,
    vertexShader:`varying vec3 ray;void main(){ray=position;gl_Position=projectionMatrix*viewMatrix*vec4(cameraPosition+position,1.);}`,
    fragmentShader:`varying vec3 ray;${sky}
    void main(){gl_FragColor=vec4(palette(normalize(ray)),1.);
    #include <tonemapping_fragment>
    #include <colorspace_fragment>
    }`
 }));
 dome.frustumCulled=false;dome.renderOrder=-1;scene.add(dome);
 const plane=new T.PlaneGeometry(165,165,low?96:180,low?96:180);
 const shader={
    uniforms:{time,density,tDiffuse:{value:null},textureMatrix:{value:null},color:{value:null}},
    vertexShader:`uniform float time;varying vec3 p;uniform mat4 textureMatrix;varying vec4 uvMirror;
    void main(){
      uvMirror=textureMatrix*vec4(position,1.);
      p=(modelMatrix*vec4(position,1.)).xyz;
      p.y+=.042*sin(dot(p.xz,vec2(.7,2.1))-2.*time)+.021*sin(dot(p.xz,vec2(-2.3,1.2))-3.*time);
      gl_Position=projectionMatrix*viewMatrix*vec4(p,1.);
    }`,
    fragmentShader:`uniform float time,density;varying vec3 p;uniform sampler2D tDiffuse;varying vec4 uvMirror;
    void main(){
      vec3 eye=normalize(cameraPosition-p);
      vec2 q=p.xz;
      vec2 slope=vec2(0.);
      for(int i=0;i<6;i++){
        float f=float(i);
        float k=2.2*exp2(f*.91);
        vec2 dir=vec2(sin(3.7*f+.3),cos(3.7*f+.3));
        float ph=k*dot(q,dir)-floor(sqrt(2.*k)+.5)*time;
        float damp=1.-smoothstep(.55,3.2,fwidth(ph));
        slope+=.057*dir*cos(ph+.4*sin(q.x+q.y*1.5+time))*damp;
      }
      vec3 n=normalize(vec3(-slope.x,1.,-slope.y));
      float fres=.02+.98*pow(1.-clamp(dot(n,eye),0.,1.),5.);
      vec3 r=reflect(-eye,n);
      vec2 coord=uvMirror.xy/uvMirror.w+slope*vec2(.085,.24);
      vec3 reflection=texture2D(tDiffuse,clamp(coord,.001,.999)).rgb;
      vec3 col=mix(vec3(.016,.125,.142),reflection,fres);
      col+=vec3(1.,.68,.39)*pow(max(dot(r,normalize(vec3(-.29,.18,-1.))),0.),800.)*.75;
      float dist=length(cameraPosition-p);
      col=mix(col,vec3(.54,.57,.55),1.-exp(-dist*dist*density*density*.5));
      gl_FragColor=vec4(col,1.);
      #include <tonemapping_fragment>
      #include <colorspace_fragment>
    }`
 };
 const water=new Reflector(plane,{shader,textureWidth:low?320:640,textureHeight:low?180:360,multisample:0});
 water.rotation.x=-Math.PI/2;water.position.y=-.88;water.name='Tide';scene.add(water);
 const uniforms=(water.material as T.ShaderMaterial).uniforms;
 return (phase:number)=>{
    uniforms.time.value=phase;
    uniforms.density.value=scene.fog instanceof T.FogExp2?scene.fog.density:.035;
 };
}
