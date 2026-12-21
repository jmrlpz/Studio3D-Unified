/** Served browser proof: one camera, one renderer, one in-memory mesh swap. */
import * as T from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';

const width=256, height=192;
const policy={dimensions_px:[width,height],tone_mapping:'ACESFilmic',exposure:0.018,
  background_linear_rgb:[0.045,0.059,0.078],animation:'locked static',antialias:true};

function controls(scene) {
  scene.updateMatrixWorld(true);
  const cameras=[], lights=[];
  scene.traverse(o => {
    if(o.isCamera) cameras.push({name:o.name,world:o.matrixWorld.toArray(),projection:o.projectionMatrix.toArray()});
    if(o.isLight) lights.push({name:o.name,world:o.matrixWorld.toArray(),type:o.type,color:o.color.toArray(),
      intensity:o.intensity,distance:o.distance,decay:o.decay,angle:o.angle,penumbra:o.penumbra});
  });
  if(cameras.length!==1 || !lights.length) throw Error('Expected one authored camera and at least one light');
  return {cameras,lights};
}

function patch(before,fresh) {
  const target=before.getObjectByName('upright'), replacement=fresh.getObjectByName('upright');
  if(!target?.isMesh || !replacement?.isMesh || target.children.length || replacement.children.length)
    throw Error('Expected exactly one verified upright leaf mesh per scene');
  const parent=target.parent, index=parent.children.indexOf(target);
  parent.remove(target);
  parent.add(replacement.clone());
  parent.children.splice(index,0,parent.children.pop());
}

function difference(a,b) {
  let count=0,x0=width,y0=height,x1=-1,y1=-1;
  for(let i=0;i<a.length;i+=4) {
    if(a[i]===b[i] && a[i+1]===b[i+1] && a[i+2]===b[i+2] && a[i+3]===b[i+3]) continue;
    const x=(i/4)%width,y=height-1-Math.floor(i/4/width);
    count++; x0=Math.min(x,x0); y0=Math.min(y,y0); x1=Math.max(x,x1); y1=Math.max(y,y1);
  }
  return {pixels:count,bounds_xyxy_inclusive:count?[x0,y0,x1,y1]:null};
}

const digest=async bytes => Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes)),
  v=>v.toString(16).padStart(2,'0')).join('');

export async function verifySwap() {
  const [a,b]=await Promise.all(['/baseline.glb','/candidate.glb'].map(
    name=>new GLTFLoader().loadAsync(name)));
  const before=a.scene, fresh=b.scene;
  const beforeControls=controls(before), freshControls=controls(fresh);
  if(JSON.stringify(beforeControls)!==JSON.stringify(freshControls))
    throw Error('Fresh candidate camera or lights mismatch');
  const sourceCamera=a.cameras[0];
  const camera=sourceCamera.clone();
  sourceCamera.matrixWorld.decompose(camera.position,camera.quaternion,camera.scale);
  camera.updateMatrixWorld(true);
  const canvas=document.querySelector('canvas');
  const gl=canvas.getContext('webgl2',{alpha:false,antialias:policy.antialias,preserveDrawingBuffer:true});
  if(!gl) throw Error('WebGL2 unavailable');
  const renderer=new T.WebGLRenderer({canvas,context:gl});
  renderer.setSize(width,height,false);
  renderer.toneMapping=T.ACESFilmicToneMapping;
  renderer.toneMappingExposure=policy.exposure;
  const debug=gl.getExtension('WEBGL_debug_renderer_info');
  const adapter=String(gl.getParameter(debug?debug.UNMASKED_RENDERER_WEBGL:gl.RENDERER));
  const capture=async scene=>{
    scene.background=new T.Color(...policy.background_linear_rgb);
    renderer.render(scene,camera);
    const pixels=new Uint8Array(width*height*4);
    gl.readPixels(0,0,width,height,gl.RGBA,gl.UNSIGNED_BYTE,pixels);
    const colors=new Set();
    for(let i=0;i<pixels.length && colors.size<32;i+=4)
      colors.add((pixels[i]<<16)|(pixels[i+1]<<8)|pixels[i+2]);
    if(gl.isContextLost() || gl.getError()!==gl.NO_ERROR || colors.size<4)
      throw Error('Invalid or blank WebGL2 readback');
    return {pixels,proof:{png:canvas.toDataURL('image/png'),rgba_bottom_up_sha256:await digest(pixels),
      sampled_colors_lower_bound:colors.size}};
  };
  try {
    const baseline=await capture(before);
    patch(before,fresh);
    const patchedControls=controls(before);
    if(JSON.stringify(beforeControls)!==JSON.stringify(patchedControls))
      throw Error('Protected camera or light changed in live patch');
    const swapped=await capture(before);
    const reload=await capture(fresh);
    return {
      adapter,software:/swiftshader|llvmpipe|softpipe|software/i.test(adapter)?true:null,
      policy,controls:beforeControls,protected_controls_unchanged:true,
      frames:{baseline:baseline.proof,swapped:swapped.proof,fresh:reload.proof},
      baseline_to_swapped:difference(baseline.pixels,swapped.pixels),
      swapped_to_fresh:difference(swapped.pixels,reload.pixels),
    };
  } finally {
    renderer.dispose();
  }
}
