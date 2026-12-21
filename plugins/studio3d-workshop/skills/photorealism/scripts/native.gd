# A Godot 4 preset for a StandardMaterial3D and Camera3D. Caller controls saving.
extends RefCounted

static func snapshot(camera: Camera3D, surface: StandardMaterial3D, target: Node3D) -> Dictionary:
    return {"fov_degrees": camera.fov, "roughness": surface.roughness,
        "metallic": surface.metallic, "height": target.position.y}

static func apply(camera: Camera3D, surface: StandardMaterial3D, target: Node3D, patch: Dictionary) -> bool:
    var limits := {"fov_degrees": [1, 175], "roughness": [0, 1], "metallic": [0, 1], "height": [-1e5, 1e5]}
    for key in patch:
        if not limits.has(key) or typeof(patch[key]) not in [TYPE_FLOAT, TYPE_INT]:
            return false
        if not is_finite(patch[key]) or patch[key] < limits[key][0] or patch[key] > limits[key][1]:
            return false
    camera.fov = patch.get("fov_degrees", camera.fov)
    surface.roughness = patch.get("roughness", surface.roughness)
    surface.metallic = patch.get("metallic", surface.metallic)
    target.position.y = patch.get("height", target.position.y)
    return true
