"""Optional native no-render check of the staged .blend material updater."""
import hashlib
import json
import sys
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from studio3d.tech_materials import apply_principled, restore_principled


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def veto(fn, reason):
    try:
        fn()
    except ValueError as ex:
        assert reason in str(ex), ex
    else:
        raise AssertionError(f'Expected veto: {reason}')


def get_shader(material):
    return material.node_tree.nodes.get('Principled BSDF')


def state(material):
    n = get_shader(material)
    return tuple(n.inputs['Base Color'].default_value) + (
        n.inputs['IOR'].default_value, n.inputs['Roughness'].default_value)


def main():
    args = sys.argv[sys.argv.index('--')+1:]
    if len(args) != 2:
        raise ValueError('Expected report.json and a new output directory')
    report = json.loads(Path(args[0]).read_text(encoding='utf-8'))
    out = Path(args[1]).resolve()
    out.mkdir(parents=True, exist_ok=False)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.mesh.primitive_plane_add()
    material = bpy.data.materials.new('Explicit staged test material')
    material.use_nodes = True
    bpy.context.object.data.materials.append(material)
    tree = material.node_tree
    n = get_shader(material)
    n.distribution = 'GGX'
    p = report['initial']
    n.inputs['Base Color'].default_value = (*p['base_rgb'], .37)
    for name, k in [('Roughness', 'roughness'), ('IOR', 'ior')]:
        n.inputs[name].default_value = p[k]
    # Inactive graph link must survive even though this fixture never emits.
    color = tree.nodes.new('ShaderNodeRGB')
    tree.links.new(color.outputs[0], n.inputs['Emission Color'])
    src, dst = out/'source.blend', out/'staged.blend'
    bpy.ops.wm.save_as_mainfile(filepath=str(src))
    original = state(material)
    original_sha = sha(src)

    veto(lambda: apply_principled(material, dict(report, status='held')), 'accepted')
    assert state(material) == original

    value = tree.nodes.new('ShaderNodeValue')
    link = tree.links.new(value.outputs[0], n.inputs['Roughness'])
    veto(lambda: apply_principled(material, report), 'linked')
    assert n.inputs['Roughness'].is_linked and state(material) == original
    tree.links.remove(link)
    tree.nodes.remove(value)

    n.inputs['Metallic'].default_value = 1
    veto(lambda: apply_principled(material, report), 'Metallic')
    assert state(material) == original
    n.inputs['Metallic'].default_value = 0

    n.inputs['IOR'].default_value = 1.19
    changed = state(material)
    veto(lambda: apply_principled(material, report), 'does not match')
    assert state(material) == changed
    n.inputs['IOR'].default_value = original[-2]

    change = apply_principled(material, report)
    edited = state(material)
    assert edited != original and edited[3] == original[3]
    assert n.inputs['Emission Color'].links[0].from_node == color
    # Restoration must refuse to overwrite an intervening user edit.
    n.inputs['IOR'].default_value = 1.19
    veto(lambda: restore_principled(material, change), 'does not match')
    assert abs(n.inputs['IOR'].default_value-1.19) < 1e-6
    n.inputs['IOR'].default_value = edited[-2]
    restore_principled(material, change)
    assert state(material) == original and n.inputs['Emission Color'].is_linked
    change = apply_principled(material, report)

    bpy.ops.wm.save_as_mainfile(filepath=str(dst))
    bpy.ops.wm.open_mainfile(filepath=str(dst), use_scripts=False)
    reopened = bpy.data.materials[change['material']]
    assert state(reopened) == edited
    assert get_shader(reopened).inputs['Emission Color'].is_linked
    assert sha(src) == original_sha
    (out/'native-apply.json').write_text(json.dumps(dict(status='passed', blender=bpy.app.version_string,
        change=change, source_unchanged_sha256=original_sha, staged_sha256=sha(dst),
        checked=['accepted only', 'linked edited socket veto', 'metallic veto', 'stale baseline veto',
                 'inactive link/alpha preserved', 'stale rollback veto', 'exact rollback', 'staged reopen']), indent=2)+'\n',
        encoding='utf-8')
    print('Native material apply/rollback checks passed')


if __name__ == '__main__':
    main()
