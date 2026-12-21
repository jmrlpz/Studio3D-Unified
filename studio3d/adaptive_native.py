"""Bounded native diagnostics for editable adaptive Scene.v1 blocks."""
import math
import struct
import time

from PIL import Image, ImageStat

from .base import ROOT, Exhausted, Missing, blender, digest, hashes, invoke
from .base import parse, read, require, root_dir, stamp, write
from .workshop import prepare

_BACKEND = 'blender-cycles-cpu'
_ARTIFACTS = dict(source='workshop.blend', glb='workshop.glb', hero='hero.png',
                  alternate='alternate.png', receipt='receipt.json')


def _close(a, b):
    return len(a)==len(b) and all(math.isclose(x, y, abs_tol=2e-6, rel_tol=0) for x, y in zip(a,b))


def _y_up(pos):
    x,y,z=pos
    return [x,z,-y]


def _glb_evidence(path, spec, saved):
    """Independently verify transform/unit evidence in the Khronos-validated fixture."""
    with path.open('rb') as stream:
        magic, version, size, length, chunk = struct.unpack('<4sIII4s', stream.read(20))
        require(magic==b'glTF' and version==2 and size==path.stat().st_size
                and chunk==b'JSON' and 0<length<1_000_000, 'Unexpected GLB header')
        doc = parse(stream.read(length).decode('utf-8'))
    main = doc['scenes'][doc.get('scene',0)]
    roots = [doc['nodes'][i] for i in main['nodes']]
    names = {o['name']:o for o in roots}
    require(len(roots)==len(names) and set(names)=={r['id'] for r in spec['objects']}|{'Camera','Key light'},
            'GLB names or root membership differ from source')
    require('camera' in names['Camera'] and _close(names['Camera']['translation'], _y_up(spec['eye_m'])),
            'GLB camera position did not convert to Y-up')
    light=names['Key light']
    require('KHR_lights_punctual' in light.get('extensions',{}) and _close(
        light['translation'], _y_up(spec['key_m'])), 'GLB point light not found at expected Y-up position')
    result={}
    for row in spec['objects']:
        name=row['id']
        node=names[name]
        require(not {'matrix','children','rotation','scale'}&node.keys(),
                'This evidence path expects flat, untranslated local axes')
        translation=node.get('translation',[0,0,0])
        require(_close(translation,_y_up(row['center_m'])), 'GLB mesh center did not convert to Y-up')
        primitives=doc['meshes'][node['mesh']]['primitives']
        require(len(primitives)==1, 'Expected single editable material assignment')
        primitive=primitives[0]
        attrs=primitive['attributes']
        require({'POSITION','NORMAL','TEXCOORD_0'}<=attrs.keys(), 'GLB position, normal, or UV missing')
        access=doc['accessors'][attrs['POSITION']]
        scene_aabb=[[translation[i]+access[k][i] for i in range(3)] for k in ('min','max')]
        lo,hi=saved['meshes'][name]['bounds']
        expected_aabb=[[lo[0],lo[2],-hi[1]],[hi[0],hi[2],-lo[1]]]
        require(all(_close(x,y) for x,y in zip(scene_aabb,expected_aabb)), 'GLB Y-up bounds differ from native')
        material=doc['materials'][primitive['material']]['pbrMetallicRoughness']
        require(_close(material.get('baseColorFactor',[1,1,1,1]),row['color']+[1])
                and _close([material.get('roughnessFactor',1), material.get('metallicFactor',1)],
                           [row['roughness'],row['metallic']]), 'GLB material controls differ from input')
        result[name]=dict(bounds_m=scene_aabb, attributes=sorted(attrs),
                          material=doc['materials'][primitive['material']]['name'])
    return dict(coordinates='right-handed Y-up', units='m', meshes=result,
                camera=names['Camera']['translation'], light=light['translation'])


def _images(out):
    observations={}
    for view in ('hero','alternate'):
        with Image.open(out / _ARTIFACTS[view]) as im:
            require(im.format=='PNG' and im.size==(256,192), 'Diagnostic capture dimensions differ')
            rgb=im.convert('RGB')
            stdev=ImageStat.Stat(rgb).stddev
            require(max(stdev)>3, 'Diagnostic readback is effectively blank')
            observations[view]=dict(width=im.width,height=im.height,rgb_stddev=stdev)
    require(digest(out / 'hero.png') != digest(out / 'alternate.png'), 'Duplicate captures')
    return observations


def _finish_config(finish, scene, comparison):
    if finish is None:
        return None
    require(comparison, 'A scoped finish needs a matched comparison plan')
    require(isinstance(finish,dict) and set(finish)=={'kind','asset_id','axis','spacing_m'}
            and finish['kind']=='brushed_metal', 'Expected an allowlisted brushed-metal preset')
    aid,axis,pitch=(finish[k] for k in ('asset_id','axis','spacing_m'))
    require(isinstance(aid,str) and aid not in scene['protect'],
            'Finish target is protected or unidentified')
    obj=next((o for o in scene['objects'] if o['id']==aid),None)
    require(obj is not None and obj['shape']=='box' and obj['metallic']>=.9
            and .25<=obj['roughness']<=.55,'Finish target needs a bounded untreated conductor box')
    require(isinstance(axis,str) and axis.lower() in {'x','y','z'}, 'Expected local brush axis x, y, or z')
    require(type(pitch) in (int,float) and .00007<=pitch<=.001,
            'Brush characteristic spacing must be 0.07–1.00 mm')
    return dict(kind='brushed_metal',asset_id=aid,axis=axis.lower(),spacing_m=float(pitch))


def build_native(scene_path, out, *, finish=None, comparison=False):
    """Render a small CPU diagnostic; verify the .blend by reopening in a separate process."""
    start=time.perf_counter()
    try:
        src,out=root_dir(scene_path),root_dir(out)
        require(src.is_file() and out.is_dir() and not any(out.iterdir()), 'Use an existing empty native stage')
        input_bytes=src.read_bytes() if src.stat().st_size<=8_000_000 else None
        require(input_bytes is not None, 'Oversized Scene.v1 input')
        input_hash=digest(src)
        scene=prepare(src)
        require(all(o['shape']=='box' and o['rotation_deg']==[0,0,0] for o in scene['objects']),
                'This bounded native proof only verifies axis-aligned box scenes')
        require(isinstance(comparison,bool),'Comparison flag must be boolean')
        finish=_finish_config(finish,scene,comparison)
        if comparison:
            write(out/'native-options.json',dict(comparison=True,finish=finish))
        copy=out / 'scene.json'
        copy.write_bytes(input_bytes)
        require(digest(copy)==input_hash and prepare(copy)==scene, 'Inputs changed during snapshot')
        prefix=[blender(), '-b','--factory-startup','--disable-autoexec','-t','4']
        checkpoints={}
        t0=time.perf_counter()
        log=invoke([*prefix,'--python-exit-code','1','--python',ROOT/'adapters/workshop.py',
                    '--','--adaptive',out],65 if comparison else 45)
        (out/'build.log').write_text(log,encoding='utf8')
        checkpoints['build']=time.perf_counter()-t0
        t0=time.perf_counter()
        log=invoke([*prefix,out/'workshop.blend','--python-exit-code','1','--python',
                    ROOT/'adapters/workshop_adaptive_audit.py','--',out],25)
        (out/'reopen.log').write_text(log,encoding='utf8')
        checkpoints['reopen']=time.perf_counter()-t0
        reopened=read(out/'readback.json')
        captures=read(out/'captures.json')
        require(set(captures)=={'hero','alternate'} and
                captures['hero']['camera_world_matrix']!=captures['alternate']['camera_world_matrix'],
                'Two distinct native views required')
        for name,eye in (('hero','eye_m'),('alternate','alternate_m')):
            require(_close([r[3] for r in captures[name]['camera_world_matrix'][:3]],scene[eye]),
                    'Native capture view not at requested camera')
        t0=time.perf_counter()
        invoke(['node',ROOT/'web/validate.cjs',out/'workshop.glb',out/'validation.json'],25)
        issues=read(out/'validation.json')['issues']
        require(issues['numErrors']==0,'Khronos validator rejected native GLB')
        glb=_glb_evidence(out/'workshop.glb',scene,reopened)
        checkpoints['glb_validation']=time.perf_counter()-t0
        images=_images(out)
        if comparison:
            glb['finish_boundary']=('native only; GLB preserves the original PBR scaffold without procedural brush'
                                    if finish else 'portable PBR scaffold; no finish requested')
            require((reopened['finish'] is not None)==(finish is not None),'Missing a verified native finish')
            require(all(k in reopened['material_graphs'] for k in scene['protect']),'No protected graph readback')
        require(digest(src)==input_hash, 'Original Scene.v1 changed during build')
        generated=[p.name for p in out.iterdir()]
        write(out/'receipt.json',dict(schema_version=1, observed_backend=_BACKEND,
            scene_sha256=input_hash, scene_stamp=stamp(scene), native=reopened, captures=captures,
            images=images, glb=dict(validated=True, errors=0, warnings=issues['numWarnings'],**glb),
            stage_seconds=checkpoints, elapsed_s=time.perf_counter()-start,
            hashes=hashes(out,generated), artistic_review='pending',
            **(dict(comparison=True,finish=finish,rollback='Use the unchanged Scene.v1 and no-finish derivative')
               if comparison else {}),
            caveats=['CPU static diagnostic, not interactive or GPU performance proof.',
                     'Experimental editable blockout, not judged photographic quality.']))
    except Missing as exc:
        return dict(status='unavailable',observed_backend=None,artifacts={},reason=str(exc))
    except (OSError, ValueError, RuntimeError, Exhausted, KeyError, struct.error) as exc:
        return dict(status='failed',observed_backend=None,artifacts={},
                    reason=f'{type(exc).__name__}: {str(exc)[-1400:]}')
    return dict(status='rendered', observed_backend=_BACKEND, artifacts=dict(_ARTIFACTS),
                reason='Native Blender CPU captures, editable source reopened, GLB validated.')
