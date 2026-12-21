# Engine playbooks
Choose one path based on the existing renderer; read only the relevant section.

## Unreal Engine
- Check engine version, target shader model, project rendering settings and supported hardware. Use the built-in GPU profiler/Unreal Insights and `stat unit`, `stat gpu` where available; capture baseline with a fixed level sequence.
- For compatible desktop targets, evaluate Nanite for static dense geometry, Lumen for dynamic GI/reflections, VSM for shadows. Inspect Lumen surface cache/card coverage and reflection limitations. Thin glass, translucency, foliage and deforming meshes may need separate approaches.
- Use physically calibrated materials, streaming pool and LOD budgets. Use Movie Render Queue for offline cinematic output only if supported. Do not enable expensive settings globally without profiling.
- Docs: https://dev.epicgames.com/documentation/en-us/unreal-engine/lumen-technical-details-in-unreal-engine ; https://dev.epicgames.com/documentation/en-us/unreal-engine/lumen-performance-guide-for-unreal-engine

## Unity
- Detect HDRP versus URP and package versions before editing. HDRP is the usual starting point for high-end desktop visuals; URP can be preferable for broader hardware. Verify features in the active renderer.
- Inspect Volume, exposure, reflection probes, light layers, shadow/contact settings, actual GI method. Use Frame Debugger, Profiler and supported GPU captures. Test imported normals, tangent basis, channel packing and render pipeline material compatibility.
- Docs: https://docs.unity3d.com/Manual/ ; https://docs.unity3d.com/Packages/com.unity.render-pipelines.high-definition@latest

## Godot
- Detect renderer and version: Forward+, Mobile or Compatibility. Choose supported SDFGI, VoxelGI, lightmaps and reflection probes based on scene and platform; do not assume identical features on every renderer.
- Use standard material conventions, environment tonemapping, mesh LOD, occlusion and MultiMesh for repeated objects. Verify import scale and lighting bake. Profile in editor and on exported builds.
- Docs: https://docs.godotengine.org/en/stable/tutorials/3d/index.html

## Three.js / WebGPU
- Detect installed Three.js revision, backend and existing render pipeline. Use the documented renderer-specific material/postprocessing interfaces; do not mix WebGL-only effects with WebGPU without verifying support. Use physically based materials, linear lighting and correct texture color spaces; apply output transform once.
- Use glTF assets, supported compressed textures, HDR environments and prefiltering appropriate to backend. For GI use supported baked/probe solutions or implement scoped techniques only when required. Profile browser GPU timing if supported, actual frame times otherwise; report distinction.
- Browser capture: use existing Playwright runner with fixed viewport, seed, camera and a reliable scene-ready signal; do not assume arbitrary sleeps ensure loading. Collect screenshots after shader compilation and asset readiness. Headless software rendering is not hardware qualification.
- Docs: https://threejs.org/docs/ ; https://playwright.dev/docs/screenshots

## Blender
- Use Cycles for offline reference and close-up material verification; use Eevee where appropriate for quick previews. Verify scene units, output transform, device, samples, denoise and actual output. Preserve original `.blend`.
- For asset output use glTF/FBX/USD as required by destination; verify a round trip and material/animation compatibility. Use background Python with `blender -b scene.blend --python script.py -- [args]` for deterministic inspection. The bundled `scripts/blender_audit.py` is read-only and requires Blender.
- Docs: https://docs.blender.org/manual/en/latest/

## Custom C++ / Vulkan / DirectX / WebGPU
- Preserve existing renderer architecture. Inspect frame graph, swapchain/output encoding, depth convention, resource barriers, shader BRDF and lighting units. Start with debug views and a controlled material/lighting test before changing algorithms.
- Use RenderDoc/PIX/Nsight where supported, GPU timestamps and explicit memory accounting. Validate shader compilation, device fallback, resource lifetime, resize and temporal history. Use offline reference renders to isolate algorithm errors.
- Docs: https://renderdoc.org/ ; https://developer.nvidia.com/nsight-graphics ; https://devblogs.microsoft.com/pix/
## Native bindings included in v2

For browser projects import {bind,capture} from scripts/native.mjs. Use `const control = bind('three', {camera,material,object,light,draw})` with an application-owned redraw function. Other engine names are babylon and playcanvas. Use actual PBR materials with initialized numeric values, a local transform and perspective camera. For PlayCanvas pass Camera and Entity with StandardMaterial and enable the metalness workflow in your application. For Babylon use Camera and PBRMaterial with explicit roughness and metallic. Angles exposed to presets are degrees. Horizontal modes are identified separately. Check aspect, sensor, units, texture maps and existing animation drivers before matching views.

```js
const prior = control.snapshot()
control.apply({roughness:0.28,verticalDegrees:48})
control.mount(document.querySelector('#controls'))
// Restore the live parameters when the experiment finishes.
control.apply(prior)
```

Keep presets as JSON. Controls edit live objects. Rendering stays in the application. Playwright capture(page,path) waits for window.pdevReady === true. Set this flag only after shaders, textures, deterministic camera, frame and canvas render are ready. Freeze simulation time independently. Use isolated contexts, vetted files and network restrictions. Browser screenshots were tested with Three. Babylon NullEngine and PlayCanvas properties were tested independently of display.

For Godot 4 copy scripts/native.gd into the project. Load it with preload and call snapshot(camera,standard_material,mesh) and apply(camera,standard_material,mesh,patch). Keys are fov_degrees, roughness, metallic and height. Duplicate shared materials before local changes. The caller saves the scene. Tested a headless PackedScene round trip only. Unreal and Unity use their native tools and the image and performance CLI. No live editor automation claimed.
