"""One cloudy-window look for small metric porcelain assemblies.

This sets initial light/world/color controls and two local materials. It does
not author cameras, alter mesh vertices, or stage an empty-insert state.
"""
from math import isclose


_WINDOW = {
    "id": "window", "kind": "AREA", "shape": "RECTANGLE",
    # The emitter stands in a vertical wall plane, rather than tilting down
    # like a studio softbox. Its elevated aperture still lights the tray from above.
    "location_m": [-.22, .04, .215], "aim_m": [0, 0, .215],
    "width_m": .28, "height_m": .34, "power_w": 15.0,
    "color_linear": [.92, .97, 1.0],
}
_WORLD = {"color_linear": [.50, .55, .65], "strength": .20}
_PORCELAIN_READABILITY_SCALE = .76
_MATERIALS = {
    "porcelain": {"color_linear": [.72, .681, .607], "roughness": .30,
                  "ior": 1.49, "coat_weight": .13, "coat_roughness": .23,
                  "subsurface_weight": .022, "subsurface_scale_m": .0008},
    "celadon": {"color_linear": [.235, .414, .349], "roughness": .29,
                "ior": 1.47, "coat_weight": .17, "coat_roughness": .24,
                "subsurface_weight": .016, "subsurface_scale_m": .0008},
    "clay": {"color_linear": [.46, .46, .46], "roughness": .63,
             "ior": 1.48, "coat_weight": 0.0, "coat_roughness": .30,
             "subsurface_weight": 0.0, "subsurface_scale_m": .0008},
}


def describe_look(spec, *, mode="finish", experiment="control"):
    """Pure local policy; validated geometry, framing and physical counts stay separate."""
    from copy import deepcopy

    if spec.get("kind") != "recessed_plate" or spec.get("units") != "m":
        raise ValueError("Assembly look requires a metric recessed plate.")
    if mode not in ("finish", "clay"):
        raise ValueError("Expected the finish or diagnostic clay look.")
    if (experiment not in ("control", "porcelain_readability")
            or (experiment != "control" and mode != "finish")):
        raise ValueError("Expected an allowlisted finish experiment or the unaltered control.")
    ids = [spec["body"]["id"], spec["insert"]["id"]]
    if len(set(ids)) != 2 or set(ids) & (set(spec["protection"]) | {
            "stage", "window", "camera_hero", "camera_alternate"}):
        raise ValueError("Expected two separate non-protected material targets.")
    roles = ("porcelain", "celadon") if mode == "finish" else ("clay", "clay")
    result = deepcopy(dict(mode=mode, experiment=experiment, controlled_change=None,
                         window=_WINDOW, ambient=_WORLD, display="AgX", exposure_ev=0.0,
                         surfaces={asset: dict(role=role, **_MATERIALS[role])
                                   for asset, role in zip(ids, roles)},
                         limits=["No photographic judgment from receipt.",
                                 "No underside-specific finish or baked texture.",
                                 "World/power are an authored cloudy-window proxy, not measured illuminance."]))
    if experiment == "porcelain_readability":
        body, _ = ids
        before = result["surfaces"][body]["color_linear"]
        after = [value * _PORCELAIN_READABILITY_SCALE for value in before]
        result["surfaces"][body]["color_linear"] = after
        result["controlled_change"] = dict(asset_id=body, physical_field="base_color_linear",
                                          scale=_PORCELAIN_READABILITY_SCALE,
                                          original=list(before), candidate=list(after))
    return result


def _assign_material(asset, obj, recipe):
    import bpy

    # New local, independently editable materials. Never modify a shared
    # material datablock or a stage/lighting/camera object.
    material = bpy.data.materials.new(f"{asset} · {recipe['role']}")
    material.use_nodes = True
    material.diffuse_color = (*recipe["color_linear"], 1)
    shader = material.node_tree.nodes.get("Principled BSDF")
    for socket, value in {
        "Base Color": material.diffuse_color,
        "Metallic": 0.0,
        "Roughness": recipe["roughness"],
        "IOR": recipe["ior"],
        "Coat Weight": recipe["coat_weight"],
        "Coat Roughness": recipe["coat_roughness"],
        "Subsurface Weight": recipe["subsurface_weight"],
        "Subsurface Scale": recipe["subsurface_scale_m"],
    }.items():
        shader.inputs[socket].default_value = value
    obj.data.materials.clear()
    obj.data.materials.append(material)
    return dict(material_id=material.name,
                assigned_base_color_linear=list(shader.inputs["Base Color"].default_value)[:3])


def _bind_window(scene, recipe):
    import bpy
    from mathutils import Vector

    direction = (Vector(recipe["aim_m"]) - Vector(recipe["location_m"])).normalized()
    pose = direction.to_track_quat("-Z", "Y")
    existing = scene.objects.get(recipe["id"])
    if existing is None:
        data = bpy.data.lights.new(recipe["id"], type="AREA")
        existing = bpy.data.objects.new(recipe["id"], data)
        scene.collection.objects.link(existing)
        existing.location = recipe["location_m"]
        existing.rotation_mode = "QUATERNION"
        existing.rotation_quaternion = pose
        data.shape = recipe["shape"]
        data.size, data.size_y = recipe["width_m"], recipe["height_m"]
        data.energy, data.color = recipe["power_w"], recipe["color_linear"]
    else:
        def near(x, y):
            return isclose(x, y, rel_tol=0, abs_tol=2e-6)

        if (existing.type != "LIGHT" or existing.data.type != "AREA"
                or existing.data.shape != recipe["shape"]
                or not all(near(v, p) for v, p in zip(existing.location, recipe["location_m"]))
                or not all(near(v, p) for v, p in zip(existing.data.color, recipe["color_linear"]))
                or not near(existing.data.size, recipe["width_m"])
                or not near(existing.data.size_y, recipe["height_m"])
                or not near(existing.data.energy, recipe["power_w"])
                or abs(existing.rotation_quaternion.dot(pose)) < 1 - 1e-7):
            raise ValueError("Existing protected window differs from the pinned assembly look.")
    return dict(id=existing.name, kind=existing.data.type, shape=existing.data.shape,
                location_m=list(existing.location), orientation_wxyz=list(existing.rotation_quaternion),
                width_m=existing.data.size, height_m=existing.data.size_y,
                power_w=existing.data.energy, color_linear=list(existing.data.color))


def _bind_world(scene, recipe, display, exposure):
    import bpy

    # Start a local world instead of mutating a pre-existing shared world.
    if scene.world is None or not scene.world.get("studio3d_assembly_cloud"):
        scene.world = bpy.data.worlds.new("Cloud ambient · Assembly")
        scene.world["studio3d_assembly_cloud"] = True
    scene.world.use_nodes = True
    background = scene.world.node_tree.nodes.get("Background")
    background.inputs["Color"].default_value = (*recipe["color_linear"], 1)
    background.inputs["Strength"].default_value = recipe["strength"]
    scene.view_settings.view_transform = display
    scene.view_settings.exposure = exposure
    return dict(color_linear=list(background.inputs["Color"].default_value)[:3],
                strength=background.inputs["Strength"].default_value,
                display=scene.view_settings.view_transform,
                exposure_ev=scene.view_settings.exposure)


def _camera_controls(scene):
    data = {}
    for name in ("camera_hero", "camera_alternate"):
        camera = scene.objects.get(name)
        if camera is not None and camera.type == "CAMERA":
            data[name] = dict(camera_to_world=[list(row) for row in camera.matrix_world],
                              projection=camera.data.type, lens_mm=camera.data.lens,
                              sensor_mm=[camera.data.sensor_width, camera.data.sensor_height],
                              shift=[camera.data.shift_x, camera.data.shift_y])
    return data


def tune_scene(scene, spec, objects, *, mode="finish", experiment="control"):
    """Apply initial look without changing protected camera/stage or geometry."""
    look = describe_look(spec, mode=mode, experiment=experiment)
    for name in look["surfaces"]:
        obj = objects[name]
        if (obj.name != name or scene.objects.get(name) != obj
                or obj.type != "MESH" or obj.data.users != 1):
            raise ValueError(f"{name} needs one privately editable mesh datablock.")
    if objects[spec["body"]["id"]] is objects[spec["insert"]["id"]]:
        raise ValueError("Body and insert must be separate mesh objects.")
    look["camera_controls"] = _camera_controls(scene)
    look["window"] = _bind_window(scene, look["window"])
    look["ambient"] = _bind_world(scene, look["ambient"], look["display"], look["exposure_ev"])
    for name, recipe in look["surfaces"].items():
        recipe.update(_assign_material(name, objects[name], recipe))
    return look
