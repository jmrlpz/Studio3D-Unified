"""Guarded, explicit glTF packed ORM roughness workflow for staged Blender materials."""
from .base import require

SCHEMA = 'studio3d.orm-roughness-review.v1'


def _from(socket):
    require(socket is not None and len(socket.links) == 1, 'Expected a single active input link')
    link = socket.links[0]
    require(link.is_valid and not link.is_muted, 'Inactive or ambiguous input link')
    return link.from_node, link.from_socket


def orm_roughness(material, *, apply=False):
    """Inspect an explicit ORM→separate RGB→Principled chain; stage a roughness-only repair.

    The caller designates a staged material and declares the image uses glTF ORM semantics.
    This helper cannot infer packing from RGB signal, file name, or an object's appearance.
    """
    import bpy

    require(type(apply) is bool, 'apply must be boolean')
    require(isinstance(material, bpy.types.Material) and material.is_editable and
            material.library is None and material.override_library is None and material.node_tree is not None,
            'Select a local, editable material')
    t = material.node_tree
    require(t.is_editable and t.animation_data is None and material.animation_data is None,
            'Animated or inaccessible shader graph')
    outputs = [n for n in t.nodes if n.type == 'OUTPUT_MATERIAL' and n.is_active_output]
    require(len(outputs) == 1 and outputs[0].target == 'ALL', 'Expected one active all-engine material output')
    p, _ = _from(outputs[0].inputs.get('Surface'))
    require(p.type == 'BSDF_PRINCIPLED' and not p.mute, 'Expected a direct Principled surface')
    rough = p.inputs.get('Roughness')
    sep, channel = _from(rough)
    require(rough.enabled and not rough.is_unavailable and sep.bl_idname == 'ShaderNodeSeparateColor' and
            sep.mode == 'RGB' and not sep.mute and channel.name in {'Red','Green','Blue'},
            'Roughness is not a direct RGB packed-map selector')
    tex, color = _from(sep.inputs.get('Color'))
    require(tex.type == 'TEX_IMAGE' and tex.image is not None and tex.image.source == 'FILE' and
            not tex.mute and color.name == 'Color' and tex.projection == 'FLAT' and tex.image.size[0] > 0,
            'Only a loaded flat file-image packed map is supported')
    prior = (sep, channel)
    image = tex.image
    flags = []
    if not image.colorspace_settings.is_data:
        flags.append('image is color-managed instead of data')
    if channel.name != 'Green':
        flags.append('roughness is not sourced from G')
    result = dict(schema=SCHEMA, status='healthy' if not flags else 'repairable', material=material.name,
                  source_node=tex.name, image=image.name, from_channel=channel.name,
                  color_space=image.colorspace_settings.name, reasons=flags)
    if not (apply and flags):
        return result
    if tex.inputs['Vector'].is_linked:
        uv = _from(tex.inputs['Vector'])[1]
    else:
        uv = None
    made = []
    clone = None
    try:
        data_node = tex
        if not image.colorspace_settings.is_data:
            clone = image.copy()
            clone.name = image.name + ' | data copy for roughness'
            clone.colorspace_settings.name = 'Non-Color'
            data_node = t.nodes.new('ShaderNodeTexImage')
            made.append(data_node)
            data_node.label = 'Packed ORM as data (roughness only)'
            for k in ('interpolation','extension','projection','projection_blend'):
                setattr(data_node, k, getattr(tex,k))
            data_node.image = clone
            data_node.location = (tex.location.x, tex.location.y-300)
            if uv is not None:
                t.links.new(uv, data_node.inputs['Vector'])
            else:
                data_node.inputs['Vector'].default_value = tex.inputs['Vector'].default_value
        fixed = t.nodes.new('ShaderNodeSeparateColor')
        made.append(fixed)
        fixed.label = 'ORM: green is roughness'
        fixed.mode = 'RGB'
        fixed.location = (sep.location.x, sep.location.y-220)
        t.links.new(data_node.outputs['Color'], fixed.inputs['Color'])
        t.links.new(fixed.outputs['Green'], rough)
        require(_from(rough)[1] == fixed.outputs['Green'], 'Blender did not accept the corrected route')
    except (AttributeError,RuntimeError,TypeError,ValueError):
        for node in reversed(made):
            t.nodes.remove(node)
        if clone is not None:
            bpy.data.images.remove(clone)
        if not rough.is_linked:
            t.links.new(prior[1], rough)
        raise
    return dict(result, status='staged', roughness_image=data_node.image.name,
                added_nodes=[n.name for n in made],
                note='Only this roughness branch was changed. Keep the original staged source for rollback.')
