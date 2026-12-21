/** Small derivative viewer. Source Scene.v1 remains the editable authority. */
import * as T from 'three';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';

export const width = 256, height = 192;
const direction = (p) => new T.Vector3(p[0], p[2], -p[1]);
const color = ([r,g,b]) => new T.Color(r,g,b); // Scene.v1 values are linear.

export function derive(doc) {
  const scene = new T.Scene();
  scene.background = color(doc.sky);
  const source = new T.Group();
  source.name = 'source-metres-Z-up';
  source.rotation.x = -Math.PI / 2;
  scene.add(source);
  const meshes = new Map();
  for (const row of doc.objects) {
    if (row.shape !== 'box') throw Error('Three preview currently supports only Scene.v1 boxes');
    const geometry = row.bevel_m
      ? new RoundedBoxGeometry(...row.size_m, 3, row.bevel_m)
      : new T.BoxGeometry(...row.size_m);
    const material = new T.MeshStandardMaterial({
      color: color(row.color), roughness: row.roughness, metalness: row.metallic,
      emissive: color(row.color), emissiveIntensity: row.glow,
    });
    const mesh = new T.Mesh(geometry, material);
    mesh.name = row.id;
    mesh.position.fromArray(row.center_m);
    mesh.rotation.set(...row.rotation_deg.map(T.MathUtils.degToRad), 'ZYX');
    source.add(mesh);
    meshes.set(row.id, mesh);
  }

  // Fixed diagnostic rig: same camera/lens controls, not native Cycles lighting.
  const key = new T.DirectionalLight(0xffedda, 3.2);
  key.position.copy(direction(doc.key_m));
  key.target.position.copy(direction(doc.look_m));
  scene.add(key, key.target, new T.HemisphereLight(0xd6e5fa, 0x483b33, 1.1));
  const aspect = width / height;
  const fov = T.MathUtils.radToDeg(2 * Math.atan(36 / (2 * aspect * doc.lens_mm)));
  const cameras = {};
  for (const [id, p] of [['hero',doc.eye_m],['alternate',doc.alternate_m]]) {
    const camera = new T.PerspectiveCamera(fov, aspect, 0.001, 1000);
    camera.position.copy(direction(p));
    camera.lookAt(direction(doc.look_m));
    camera.updateMatrixWorld();
    cameras[id] = camera;
  }
  scene.updateMatrixWorld(true);
  return { scene, meshes, cameras };
}

export function inspect(doc) {
  const {meshes, cameras} = derive(doc);
  return {
    three_revision: T.REVISION, bounds_frame: 'right-handed-Y-up-metres',
    camera_sensor_width_mm: 36, dimensions_px: [width, height],
    view_matrices: Object.fromEntries(Object.entries(cameras).map(([id, cam]) => [
      id, {world: cam.matrixWorld.toArray(), projection: cam.projectionMatrix.toArray()}
    ])),
    objects: [...meshes].map(([id, m]) => {
      const box = new T.Box3().setFromObject(m, true);
      return { id, bounds_m: [box.min.toArray(), box.max.toArray()], vertex_count: m.geometry.attributes.position.count };
    }),
  };
}

export function capture(doc) {
  const {scene, cameras} = derive(doc);
  const canvas = document.createElement('canvas');
  const gl = canvas.getContext('webgl2', {antialias:true, preserveDrawingBuffer:true});
  if (!gl) throw Error('WebGL2 context unavailable');
  const engine = new T.WebGLRenderer({canvas, context: gl});
  engine.setPixelRatio(1);
  engine.setSize(width, height, false);
  engine.toneMapping = T.ACESFilmicToneMapping;
  const debug = gl.getExtension('WEBGL_debug_renderer_info');
  const adapter = String(gl.getParameter(debug ? debug.UNMASKED_RENDERER_WEBGL : gl.RENDERER));
  const frames = {};
  try {
    for (const [id, camera] of Object.entries(cameras)) {
      engine.render(scene, camera);
      const pixels = new Uint8Array(width * height * 4);
      gl.readPixels(0, 0, width, height, gl.RGBA, gl.UNSIGNED_BYTE, pixels);
      const colors = new Set();
      for (let i = 0; i < pixels.length && colors.size < 32; i += 16) {
        colors.add((pixels[i]<<16) | (pixels[i+1]<<8) | pixels[i+2]);
      }
      if (gl.isContextLost() || gl.getError() !== gl.NO_ERROR || colors.size < 4)
        throw Error(`No valid nonblank WebGL2 readback (${id})`);
      frames[id] = { png: canvas.toDataURL('image/png'), sampled_colors_lower_bound: colors.size };
    }
    return { frames, adapter, software: /swiftshader|llvmpipe|softpipe|software/i.test(adapter) ? true : null };
  } finally {
    engine.dispose();
  }
}
