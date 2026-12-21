/** Verify an upright-only derivative swap against a fresh local Three.glTF load. */
import { readFileSync, statSync } from 'node:fs';
import { createHash } from 'node:crypto';
import { createRequire } from 'node:module';
import { Box3 } from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
const validator = createRequire(import.meta.url)('gltf-validator');
const hash = (bytes) => createHash('sha256').update(bytes).digest('hex');
const ordered = (x) => Array.isArray(x) ? x.map(ordered)
  : x && typeof x === 'object' ? Object.fromEntries(Object.keys(x).sort().map(k => [k, ordered(x[k])])) : x;
const signature = (obj) => hash(JSON.stringify(ordered(obj)));

function allowed(doc) {
  if (doc.asset?.version !== '2.0' || doc.scenes?.length !== 1 ||
      doc.images?.length || doc.textures?.length || doc.animations?.length || doc.skins?.length ||
      doc.nodes?.some(n => n.skin !== undefined || n.weights) ||
      doc.meshes?.some(m => m.weights || m.primitives.some(p => p.targets?.length)) ||
      doc.buffers?.some(b => Object.hasOwn(b, 'uri')) ||
      [...(doc.extensionsUsed || []), ...(doc.extensionsRequired || [])].some(x => x !== 'KHR_lights_punctual'))
    throw Error('Expected one embedded static untextured Scene with no unsupported extensions');
}

async function load(file, label) {
  const stat = statSync(file);
  if (!stat.isFile() || stat.size < 20 || stat.size > 16 * 1024 * 1024)
    throw Error(`${label}: expected local GLB <=16 MiB`);
  const data = readFileSync(file);
  const n = data.readUInt32LE(12);
  if (data.readUInt32LE(0) !== 0x46546c67 || data.readUInt32LE(4) !== 2 ||
      data.readUInt32LE(8) !== data.length || data.readUInt32LE(16) !== 0x4e4f534a ||
      n < 2 || n > data.length - 20) throw Error(`${label}: invalid GLB header`);
  allowed(JSON.parse(data.toString('utf8',20,20+n)));
  const report = await validator.validateBytes(data, {maxIssues:20,writeTimestamp:false,
    externalResourceFunction: () => Promise.reject(Error('External references not supported'))});
  if (report.issues.numErrors) throw Error(`${label}: glTF validator rejected input`);
  const loaded = await new GLTFLoader().parseAsync(data.buffer.slice(data.byteOffset,data.byteOffset+data.byteLength), '');
  loaded.scene.updateMatrixWorld(true);
  return { scene:loaded.scene, proof: {sha256:hash(data), validator: report.validatorVersion,
    errors:report.issues.numErrors, warnings:report.issues.numWarnings} };
}

function attr(a) {
  if (!a) return null;
  const sha = createHash('sha256'), sample = Buffer.alloc(8);
  for(let i=0;i<a.count;i++) for(let k=0;k<a.itemSize;k++) {
    sample.writeDoubleLE(a.getComponent(i,k));
    sha.update(sample);
  }
  const data = a.isInterleavedBufferAttribute ? a.data.array : a.array;
  return {count:a.count, width:a.itemSize, type:data.constructor.name, normalized:a.normalized, values:sha.digest('hex')};
}
function material(m) {
  const take = ['name','type','side','metalness','roughness','emissiveIntensity','opacity','alphaTest',
                'transparent','vertexColors','flatShading','depthTest','depthWrite','blending','userData'];
  return {...Object.fromEntries(take.map(k => [k,m[k]])), color:m.color?.toArray(), emissive:m.emissive?.toArray()};
}
function snapshot(o, omit=false) {
  if(omit && o.name==='upright') return {targetSlot:'upright'};
  const row={name:o.name, type:o.type, local:o.matrix.toArray(), world:o.matrixWorld.toArray(),
    visible:o.visible, extras:o.userData, children:o.children.map(k => snapshot(k,omit))};
  if(o.isMesh) row.mesh={
    index:attr(o.geometry.index), attributes:Object.fromEntries(Object.entries(o.geometry.attributes).map(([k,v]) => [k,attr(v)])),
    groups:o.geometry.groups, material:(Array.isArray(o.material)?o.material:[o.material]).map(material),
  };
  if(o.isCamera) row.camera={projection:o.projectionMatrix.toArray()};
  if(o.isLight) row.light={color:o.color.toArray(), intensity:o.intensity, distance:o.distance, decay:o.decay,
    angle:o.angle, penumbra:o.penumbra, target:o.target?.position.toArray()};
  return row;
}
function scope(scene) {
  const names=new Map(), counts={cameras:0,lights:0,meshes:0};
  scene.traverse(o => {
    if(o.isCamera) counts.cameras++;
    if(o.isLight) counts.lights++;
    if(o.isMesh) counts.meshes++;
    const scopedName=o.name.replace(/_\d+$/,'');
    if(['upright','stage','base'].includes(scopedName)) {
      if (o.name!==scopedName || names.has(o.name)) throw Error('Ambiguous protected or target scope');
      names.set(o.name,o);
    }
  });
  if(!['upright','stage','base'].every(id=>names.get(id)?.isMesh) || !counts.cameras || !counts.lights)
    throw Error('Expected upright, protected stage/base, camera and light in each GLB');
  const target=names.get('upright');
  if(target.children.length) throw Error('Target must be one leaf mesh; subtree swap forbidden');
  return {target,counts};
}

async function main() {
  // Load independently, never mutate source files. Alter one in-memory instance.
  const before=await load(process.argv[2],'baseline');
  const fresh=await load(process.argv[3],'candidate');
  const a=scope(before.scene), b=scope(fresh.scene);
  const lock0=signature(snapshot(before.scene,true));
  const lock1=signature(snapshot(fresh.scene,true));
  const pre=signature(snapshot(a.target));
  const targetBox = o => {
    const box = new Box3().setFromObject(o,true);
    return [box.min.toArray(), box.max.toArray()];
  };
  const aBounds=targetBox(a.target), bBounds=targetBox(b.target);
  const axisDelta=b.target.getWorldPosition(b.target.position.clone())
    .sub(a.target.getWorldPosition(a.target.position.clone())).toArray();
  const parent=a.target.parent, index=parent.children.indexOf(a.target);
  const target=b.target.clone();
  parent.remove(a.target);
  parent.add(target);
  parent.children.splice(index,0,parent.children.pop());
  before.scene.updateMatrixWorld(true);
  const afterLock=signature(snapshot(before.scene,true));
  const actual=signature(snapshot(before.scene));
  const expected=signature(snapshot(fresh.scene));
  const changed=pre!==signature(snapshot(target));
  const protectedUnchanged=lock0===lock1 && afterLock===lock0;
  const match=protectedUnchanged && changed && actual===expected;
  return {status:match?'equivalent':'different',
    baseline:before.proof,candidate:fresh.proof,target:'upright',target_changed:changed,
    bounds_frame:'glTF Y-up metres', baseline_target_bounds_m:aBounds,candidate_target_bounds_m:bBounds,
    target_translation_delta_m:axisDelta, scene_counts:a.counts, protected_unchanged:protectedUnchanged,
    patched_sha256:actual, fresh_sha256:expected,
    tested_controls:'Loaded graph only: position/order, cameras, lights, names/extras, untextured material and geometry attributes.',
    reason:match?'Only the named upright changed; patched graph matches independent fresh load. No live or pixel-equivalence claim.'
      : !protectedUnchanged?'Protected object, hierarchy or controls changed outside the named upright.'
      : !changed?'Target did not change; no edit equivalence established.'
      : 'Localized swap differs from fresh graph.'};
}
try {
  console.log(JSON.stringify(await main()));
} catch(e) {
  const reason = /^(Expected |Ambiguous |Target must |baseline: |candidate: )/.test(e.message)
    ? e.message : 'Local glTF validation or graph comparison could not complete.';
  console.log(JSON.stringify({status:'unavailable',reason}));
}
