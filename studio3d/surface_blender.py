# SPDX-License-Identifier: GPL-3.0-or-later
"""Explicit Blender material import for maps produced by studio3d surface."""
from pathlib import Path


def new_material(name, map_directory, *, pack=True):
    """Return a new editable material. Never auto-assign or modify existing ones."""
    from .local_path import local_path as _local
    import bpy
    path = _local(map_directory)
    names = ("basecolor-srgb.png", "orm-linear.png", "normal-opengl.png")
    for file in names:
        p = _local(path/file)
        if not p.is_file():
            raise ValueError("Missing generated map: " + file)
    images = []
    mat = None
    try:
        mat = bpy.data.materials.new(name)
        mat.use_nodes = True
        nodes, links = mat.node_tree.nodes, mat.node_tree.links
        bsdf = nodes.get("Principled BSDF")
        uv = nodes.new("ShaderNodeTexCoord")
        uv.location = (-920, 180)
        out = []
        for i, file in enumerate(names):
            node = nodes.new("ShaderNodeTexImage")
            node.label = file
            node.location = (-685, 360-i*325)
            node.extension = "EXTEND"
            # Always own the image ID: changing its color space must not touch a shared image.
            image = bpy.data.images.load(str(path/file), check_existing=False)
            images.append(image)
            image.colorspace_settings.name = "sRGB" if i == 0 else "Non-Color"
            if pack:
                image.pack()
            node.image = image
            links.new(uv.outputs["UV"],node.inputs["Vector"])
            out.append(node.outputs["Color"])
        split = nodes.new("ShaderNodeSeparateColor")
        split.location = (-350, 45)
        normal = nodes.new("ShaderNodeNormalMap")
        normal.location = (-345, -270)
        links.new(out[0],bsdf.inputs["Base Color"])
        links.new(out[1],split.inputs[0])
        links.new(split.outputs["Green"],bsdf.inputs["Roughness"])
        links.new(split.outputs["Blue"],bsdf.inputs["Metallic"])
        links.new(out[2],normal.inputs["Color"])
        links.new(normal.outputs["Normal"],bsdf.inputs["Normal"])
        return mat
    except Exception:
        if mat is not None:
            bpy.data.materials.remove(mat)
        for image in images:
            bpy.data.images.remove(image)
        raise
