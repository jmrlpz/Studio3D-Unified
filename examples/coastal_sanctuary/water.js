import * as T from 'three';
import {Reflector} from 'three/addons/objects/Reflector.js';

// Camera-space reflection plus a band of scattering derived from the actual
// master waterline. The optical depth proxy is distance from the shore.
export function tidalField(scene,segments){
 const field=document.createElement('canvas');field.width=field.height=512;
 const ctx=field.getContext('2d');ctx.fillStyle='black';ctx.fillRect(0,0,512,512);
 for(const [width,grey] of [[52,32],[26,50],[16,82],[9,165],[5,250]]){
   ctx.beginPath();ctx.strokeStyle='rgb('+[grey,grey,grey].join(',')+')';
   ctx.lineWidth=width;ctx.lineCap='round';
   for(const [a,b] of segments){
     ctx.moveTo(256+16*a[0],256-16*a[1]);ctx.lineTo(256+16*b[0],256-16*b[1]);
   }
   ctx.stroke();
 }
 const zone=new T.CanvasTexture(field);
 const dome=new T.Mesh(new T.SphereGeometry(105,40,24),new T.ShaderMaterial({
   side:T.BackSide,depthWrite:false,
   vertexShader:`varying vec3 d;void main(){d=position;gl_Position=projectionMatrix*viewMatrix*vec4(position+cameraPosition,1.);}`,
   fragmentShader:`varying vec3 d;void main(){
     vec3 v=normalize(d);float a=max(0.,dot(v,normalize(vec3(-.88,.38,.3))));
     vec3 light=mix(vec3(.72,.8,.86),vec3(.11,.29,.52),1.-exp(-4.6*max(0.,v.y)));
     gl_FragColor=vec4(light+vec3(1.,.67,.39)*(.72*pow(a,16.)+4.*pow(a,600.)),1.);
     #include <tonemapping_fragment>
     #include <colorspace_fragment>
   }`
 }));
 dome.frustumCulled=false;dome.renderOrder=-1;scene.add(dome);
 const sea=new Reflector(new T.PlaneGeometry(152,152,190,190),{
   textureWidth:640,textureHeight:360,multisample:0,
   shader:{uniforms:{tDiffuse:{value:null},textureMatrix:{value:null},color:{value:null},phase:{value:0},zone:{value:zone}},
     vertexShader:`uniform mat4 textureMatrix; uniform float phase;varying vec4 uvR;varying vec3 p;
       void main(){uvR=textureMatrix*vec4(position,1.);p=(modelMatrix*vec4(position,1.)).xyz;
       p.y+=.061*sin(dot(p.xz,vec2(1.2,.79))-2.*phase)+.036*cos(dot(p.xz,vec2(-1.,1.8))-3.*phase);
       gl_Position=projectionMatrix*viewMatrix*vec4(p,1.);}`,
     fragmentShader:`uniform sampler2D tDiffuse,zone;uniform float phase;varying vec4 uvR;varying vec3 p;
       void main(){
        vec2 slope=vec2(0.);float chop=0.;
        for(int i=0;i<7;i++){
          float j=float(i),k=1.6*exp2(.88*j);vec2 dir=vec2(cos(j*2.2+.4),sin(j*2.2+.4));
          float a=k*dot(p.xz,dir)-floor(sqrt(k*2.)+.5)*phase+.52*sin(p.x*1.7+phase+p.z);
          float weight=1.-smoothstep(.7,3.2,fwidth(a));
          slope+=.062*weight*dir*cos(a);chop+=weight*sin(a);
        }
        vec3 eye=normalize(cameraPosition-p),n=normalize(vec3(-slope.x,1.,-slope.y));
        float fres=.021+.979*pow(1.-clamp(dot(eye,n),0.,1.),5.);
        vec2 uv=clamp(uvR.xy/uvR.w+vec2(.18,.29)*slope,.002,.998);
        float coast=texture2D(zone,.5+(p.xz+1.4*slope)*vec2(1.,-1.)/32.).r;
        vec3 base=mix(vec3(.012,.063,.091),vec3(.031,.24,.216),sqrt(coast));
        vec3 c=mix(base,texture2D(tDiffuse,uv).rgb,fres);
        c+=vec3(1.,.78,.49)*pow(max(0.,dot(reflect(-eye,n),normalize(vec3(-.88,.38,.3)))),480.)*1.3;
        c=mix(c,vec3(.71,.82,.8),smoothstep(.23,.66,coast*(.88+chop*.16+.29*sin(p.z*6.-3.*phase))));
        gl_FragColor=vec4(mix(c,vec3(.72,.8,.86),smoothstep(23.,64.,length(cameraPosition-p))),1.);
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
       }`
   }});
 sea.rotation.x=-Math.PI/2;sea.position.y=-2.55;scene.add(sea);
 return seconds=>{sea.material.uniforms.phase.value=seconds*Math.PI/4};
}
