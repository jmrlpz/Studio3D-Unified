"""Apply an accepted material fit to an explicitly selected, staged Blender datablock."""
import math
from numbers import Real

CHANGE = 'studio3d.principled-change.v1'
EDITABLE = ('Roughness', 'IOR', 'Base Color')
NEUTRAL = {
    'Metallic': 0, 'Alpha': 1, 'Thin Wall': 0, 'Diffuse Roughness': 0,
    'Subsurface Weight': 0, 'Specular IOR Level': .5, 'Specular Tint': (1, 1, 1, 1),
    'Normal': (0, 0, 0), 'Anisotropic': 0, 'Transmission Weight': 0, 'Coat Weight': 0,
    'Sheen Weight': 0, 'Emission Strength': 0, 'Thin Film Thickness': 0,
}
# Earlier supported Blender node versions may omit newly added optical controls.
OPTIONAL = {'Thin Wall', 'Diffuse Roughness', 'Thin Film Thickness'}


def _need(condition, message):
    if not condition:
        raise ValueError(message)


def _close(x, y):
    if isinstance(x, Real):
        return isinstance(y, Real) and math.isclose(x, y, abs_tol=2e-6, rel_tol=0)
    return len(x) == len(y) and all(_close(a, b) for a, b in zip(x, y, strict=True))


def _node(material):
    # Import only when applying; importing/fitting elsewhere does not require Blender.
    import bpy
    _need(isinstance(material, bpy.types.Material) and material.is_editable and material.use_nodes
          and material.library is None and material.override_library is None,
          'Select an editable local Blender material with nodes in the staged scene')
    tree = material.node_tree
    _need(tree is not None and tree.is_editable and tree.animation_data is None and material.animation_data is None,
          'Animated or inaccessible material/node tree; preserve the original and inspect its drivers')
    outputs = [n for n in tree.nodes if n.type == 'OUTPUT_MATERIAL' and n.is_active_output]
    _need(len(outputs) == 1 and outputs[0].target == 'ALL', 'Require one active all-engine material output')
    out = outputs[0]
    surface = out.inputs.get('Surface')
    _need(surface is not None and len(surface.links) == 1, 'Surface needs one direct Principled connection')
    link = surface.links[0]
    node = link.from_node
    _need(link.is_valid and not link.is_muted and node.type == 'BSDF_PRINCIPLED' and
          not node.mute and node.distribution == 'GGX',
          'Active surface must be direct, unmuted Principled with GGX distribution')
    _need(not any(out.inputs[k].is_linked for k in ('Volume', 'Displacement')),
          'Volume or displacement on active output is outside this calibration')
    for key, kind in zip(EDITABLE, ('VALUE', 'VALUE', 'RGBA'), strict=True):
        s = node.inputs.get(key)
        _need(s is not None and s.type == kind and s.enabled and not s.is_unavailable and
              not s.is_property_readonly('default_value'), f'{key} is inaccessible')
        _need(not s.is_linked, f'{key} is linked; refusing to replace a texture or procedural signal')
    for key, target in NEUTRAL.items():
        s = node.inputs.get(key)
        if s is None and key in OPTIONAL:
            continue
        _need(s is not None and not s.is_linked and _close(s.default_value, target),
              f'{key} is linked, unavailable or not at the neutral dielectric value')
    return node


def _state(node):
    return dict(roughness=float(node.inputs['Roughness'].default_value),
                ior=float(node.inputs['IOR'].default_value),
                base_color_rgba=list(node.inputs['Base Color'].default_value))


def _format(p, rgba):
    from .tech_materials import I, R, number
    _need(isinstance(p, dict), 'Missing calibration material parameters')
    rgb = p.get('base_color_rgba' if rgba else 'base_rgb')
    _need(isinstance(rgb, list) and len(rgb) == (4 if rgba else 3), 'Invalid linear base color')
    return dict(roughness=number(p.get('roughness'), 'roughness', *R),
                ior=number(p.get('ior'), 'ior', *I),
                base_color_rgba=[number(c, 'linear base color', 0, 1) for c in rgb])


def _match(actual, expected):
    return all(_close(actual[k], v) for k, v in expected.items())


def _replace(node, before, desired):
    def change(p):
        for name, k in zip(EDITABLE, ('roughness', 'ior', 'base_color_rgba'), strict=True):
            node.inputs[name].default_value = p[k]
    try:
        change(desired)
        actual = _state(node)
        _need(_match(actual, desired), 'Blender refused or clamped a calibrated value')
        return actual
    except (AttributeError, RuntimeError, TypeError, ValueError) as problem:
        try:
            change(before)
            if _state(node) != before:
                raise RuntimeError('Rollback readback disagrees')
        except (AttributeError, RuntimeError, TypeError, ValueError) as rollback:
            raise RuntimeError('Material edit and rollback failed. Discard unsaved staged scene.') from rollback
        raise ValueError('Blender material edit failed; original socket values restored') from problem


def _hash(value):
    return isinstance(value, str) and len(value) == 64 and all(c in '0123456789abcdef' for c in value)


def apply_principled(material, accepted_report, *, expected_initial=True):
    """Apply exactly three editable sockets on an explicit staged Material; never save/load."""
    from .tech_materials import OUTPUT
    p = accepted_report
    _need(type(expected_initial) is bool, 'expected_initial must be a boolean')
    _need(isinstance(p, dict) and p.get('schema') == OUTPUT and p.get('status') == 'accepted' and
          p.get('reasons') == [] and p.get('selected') == p.get('proposal') and
          _hash(p.get('request_sha256')),
          'Require a trusted accepted material calibration report')
    selected = _format(p.get('selected'), False)
    initial = _format(p.get('initial'), False)
    node = _node(material)
    before = _state(node)
    _format(before, True)
    if expected_initial:
        initial['base_color_rgba'].append(before['base_color_rgba'][3])
        _need(_match(before, initial), 'Material does not match calibration initial socket values')
    selected['base_color_rgba'].append(before['base_color_rgba'][3])
    after = _replace(node, before, selected)
    return dict(schema=CHANGE, material=material.name, shader=node.name, before=before, after=after,
                request_sha256=p['request_sha256'])


def restore_principled(material, change):
    """Restore pre-application values if the explicit staged material is still unchanged."""
    _need(isinstance(change, dict) and change.get('schema') == CHANGE, 'Invalid material rollback evidence')
    prior = _format(change.get('before'), True)
    after = _format(change.get('after'), True)
    node = _node(material)
    _need(material.name == change.get('material') and node.name == change.get('shader'),
          'Rollback evidence does not identify this staged material/node')
    current = _state(node)
    _need(_match(current, after), 'Material does not match recorded calibration application; not restoring')
    return _replace(node, current, prior)


def stage_masked_roughness(material, mask, delta):
    """Wrap the selected staged material's roughness signal; leave original graph live."""
    import bpy
    from .tech_materials import number
    delta = number(delta, 'roughness delta', -.20, .20)
    _need(abs(delta) > 1e-6, 'A baseline requires no graph edits')
    _need(isinstance(material, bpy.types.Material) and material.is_editable and material.use_nodes
          and material.library is None and material.override_library is None,
          'Select a local editable staged material')
    tree = material.node_tree
    _need(tree.is_editable and tree.animation_data is None and material.animation_data is None,
          'Staging an animated/driven graph is unsupported')
    outs = [n for n in tree.nodes if n.type == 'OUTPUT_MATERIAL' and n.is_active_output]
    _need(len(outs) == 1 and outs[0].target == 'ALL', 'Require one active all-engine material output')
    surface = outs[0].inputs['Surface']
    _need(len(surface.links) == 1 and surface.links[0].is_valid and not surface.links[0].is_muted,
          'Require one active material surface')
    shader = surface.links[0].from_node
    _need(shader.type == 'BSDF_PRINCIPLED' and not shader.mute,
          'Require a direct Principled surface; not a group or shader mix')
    r = shader.inputs.get('Roughness')
    _need(r is not None and r.type == 'VALUE' and r.enabled and not r.is_unavailable,
          'Roughness socket is inaccessible')
    _need(isinstance(mask, bpy.types.NodeSocket) and mask.id_data == tree and mask.is_output
          and mask.type == 'VALUE' and mask.enabled and not mask.is_unavailable,
          'Mask must be an explicit scalar output in the same staged material node tree')
    original = list(r.links)
    _need(len(original) <= 1 and all(link.is_valid and not link.is_muted
          and link.from_socket.type == 'VALUE' for link in original),
          'Require an unlinked value or one active scalar roughness input')
    _need(not any(n.get('studio3d_finish_v1') for n in tree.nodes),
          'Stage each new candidate from the original material graph')
    # Reject a feedback loop or an already unsupported downstream shader mask.
    pending, visited = [mask.node], set()
    while pending:
        n = pending.pop()
        if n.name in visited:
            continue
        _need(n != shader, 'Mask depends on the destination shader')
        visited.add(n.name)
        pending.extend(link.from_node for i in n.inputs for link in i.links)
    upstream = original[0].from_socket if original else None
    default = r.default_value
    made = []
    try:
        def node(op, label, x, y):
            a = tree.nodes.new('ShaderNodeMath')
            made.append(a)
            a.operation, a.label = op, label
            a.location = shader.location.x+x, shader.location.y+y
            a['studio3d_finish_v1'] = True
            return a
        def value(source, dest):
            if source is None:
                dest.default_value = default
            else:
                tree.links.new(source, dest)
        a = node('ADD', 'Finish: bounded roughness offset', -650, -260)
        a.inputs[1].default_value = delta
        a.use_clamp = True
        value(upstream, a.inputs[0])
        b = node('SUBTRACT', 'Finish: difference from original', -430, -260)
        tree.links.new(a.outputs[0], b.inputs[0])
        value(upstream, b.inputs[1])
        c = node('MULTIPLY', 'Finish: mask [0,1]', -430, -460)
        c.inputs[1].default_value = 1
        c.use_clamp = True
        tree.links.new(mask, c.inputs[0])
        d = node('MULTIPLY_ADD', 'Finish: mask blend, preserves original at zero', -215, -260)
        tree.links.new(b.outputs[0], d.inputs[0])
        tree.links.new(c.outputs[0], d.inputs[1])
        value(upstream, d.inputs[2])
        tree.links.new(d.outputs[0], r)
        _need(len(r.links) == 1 and r.links[0].is_valid and r.links[0].from_node == d,
              'Blender did not accept the staged roughness connection')
    except (AttributeError, RuntimeError, TypeError, ValueError):
        for n in reversed(made):
            tree.nodes.remove(n)
        if upstream is not None and not r.is_linked:
            tree.links.new(upstream, r)
        raise
    return dict(schema='studio3d.masked-roughness-change.v1', material=material.name, shader=shader.name,
                delta=delta, original_node=upstream.node.name if upstream is not None else None,
                original_socket=upstream.identifier if upstream is not None else None,
                original_default=None if upstream is not None else default,
                mask_node=mask.node.name, mask_socket=mask.identifier,
                added_nodes=[n.name for n in made], note='Use derivative only if independently accepted. Source stays untouched.')
