# SPDX-License-Identifier: GPL-3.0-or-later
"""Read-only inventory of the active scene of a trusted Blender file."""

import argparse
import json
import math
import sys
from itertools import islice
from pathlib import Path

import bpy


ROW_LIMIT = 256
ASSIGNMENT_LIMIT = 64
SCENE_LIMIT = 64
GEOMETRY_TYPES = {"MESH", "CURVE", "SURFACE", "FONT", "META", "CURVES", "POINTCLOUD", "VOLUME", "GREASEPENCIL"}


def assignments(items, name):
    return {
        "names": [name(item) for item in islice(items, ASSIGNMENT_LIMIT)],
        "total": len(items),
        "truncated": len(items) > ASSIGNMENT_LIMIT,
    }


def world_bounds(obj, graph):
    if obj.type not in GEOMETRY_TYPES:
        return {"status": "unsupported", "reason": "object_type"}
    try:
        evaluated = obj.evaluated_get(graph)
        local = list(evaluated.bound_box)
        if len(local) != 8 or all(tuple(corner) == (-1.0, -1.0, -1.0) for corner in local):
            return {"status": "unavailable"}
        matrix = evaluated.matrix_world
        points = [
            tuple(sum(matrix[row][col] * corner[col] for col in range(3)) + matrix[row][3] for row in range(3))
            for corner in local
        ]
        if not all(math.isfinite(value) for point in points for value in point):
            return {"status": "unavailable", "reason": "nonfinite"}
        return {
            "status": "available",
            "min": [min(point[axis] for point in points) for axis in range(3)],
            "max": [max(point[axis] for point in points) for axis in range(3)],
        }
    except (AttributeError, ReferenceError, RuntimeError, TypeError, ValueError):
        return {"status": "unavailable", "reason": "evaluation_failed"}


def object_record(obj, graph):
    mesh = obj.data if obj.type == "MESH" else None
    return {
        "name": obj.name,
        "type": obj.type,
        "original_mesh_counts": (
            {"vertices": len(mesh.vertices), "edges": len(mesh.edges), "polygons": len(mesh.polygons)}
            if mesh is not None else None
        ),
        "collections": assignments(obj.users_collection, lambda collection: collection.name),
        "material_slots": assignments(
            obj.material_slots, lambda slot: slot.material.name if slot.material is not None else None
        ),
        "evaluated_world_aabb_blender_units": world_bounds(obj, graph),
    }


def inventory():
    scene = bpy.context.scene
    graph = bpy.context.evaluated_depsgraph_get()
    objects = scene.objects
    render = scene.render
    units = scene.unit_settings
    return {
        "schema_version": 1,
        "scenes": {
            "names": [item.name for item in islice(bpy.data.scenes, SCENE_LIMIT)],
            "total": len(bpy.data.scenes),
            "truncated": len(bpy.data.scenes) > SCENE_LIMIT,
        },
        "active_scene": {
            "name": scene.name,
            "view_layer": bpy.context.view_layer.name,
            "units": {"system": units.system, "scale_length": units.scale_length, "length_unit": units.length_unit},
            "active_camera": scene.camera.name if scene.camera is not None else None,
            "render": {
                "engine": render.engine,
                "resolution_x": render.resolution_x,
                "resolution_y": render.resolution_y,
                "resolution_percentage": render.resolution_percentage,
            },
            "object_count": len(objects),
            "mesh_object_count": sum(obj.type == "MESH" for obj in objects),
            "object_rows_truncated": len(objects) > ROW_LIMIT,
            "objects": [object_record(obj, graph) for obj in islice(objects, ROW_LIMIT)],
        },
        "limitations": [
            "Only the active scene has object details; evaluated bounds use its current frame and view layer.",
            "Bounds enclose the evaluated Blender-reported box, not an exact rendered silhouette or an instance aggregate.",
            "Mesh counts are from original datablocks and do not include modifier or instance output.",
            "Collection assignments are direct memberships; material slots are object assignments, not shader analysis.",
            "Topology quality, visibility, and photorealism are not evaluated.",
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, help="Create a new JSON report; never overwrite an existing path.")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    payload = json.dumps(inventory(), ensure_ascii=True, allow_nan=False, indent=2) + "\n"
    if args.out is None:
        print(payload, end="")
    else:
        with args.out.open("x", encoding="utf-8", newline="\n") as output:
            output.write(payload)


if __name__ == "__main__":
    main()
