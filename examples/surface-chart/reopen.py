"""Check saved material/geometry integration, then make a standalone glTF derivative."""
import json
from pathlib import Path
import struct
import sys
import bpy

out = Path(sys.argv[sys.argv.index("--")+1]).resolve()
materials = ["cover / localized", "masonry / localized"]
for name in materials:
    mat = bpy.data.materials[name]
    nodes = mat.node_tree.nodes
    assert len([n for n in nodes if n.type == "TEX_IMAGE" and n.image.packed_file]) == 3
    for socket in ("Base Color","Roughness","Metallic","Normal"):
        assert nodes.get("Principled BSDF").inputs[socket].is_linked
for name in ["Instrument / formed service boss","Facade / splayed conduit liner"]:
    obj = bpy.data.objects[name]
    assert obj.data.attributes.get("surface_role") and obj.get("formed_sections")
out.mkdir(exist_ok=True)
path = out/"Surface-Chart-Runtime.glb"
bpy.ops.export_scene.gltf(filepath=str(path),export_format="GLB",
                         export_cameras=False,export_lights=False)
bl = path.read_bytes()
magic, version, total = struct.unpack_from("<4sII",bl)
length, what = struct.unpack_from("<I4s",bl,12)
assert magic == b"glTF" and version == 2 and total == len(bl) and what == b"JSON"
gltf = json.loads(bl[20:20+length])
rows = {}
for name in materials:
    m = next(q for q in gltf["materials"] if q["name"]==name)
    values=m["pbrMetallicRoughness"]
    rows[name]=[key for key in ("baseColorTexture","metallicRoughnessTexture") if key in values]
    assert len(rows[name])==2 and "normalTexture" in m, m
    rows[name].append("normalTexture")
for name in ("Instrument / formed service boss","Facade / splayed conduit liner"):
    assert any(n.get("name")==name and "mesh" in n for n in gltf["nodes"])
assert all("bufferView" in image for image in gltf["images"])
(out/"glb-reopen.json").write_text(json.dumps(dict(materials=rows,packed_embedded_images=len(gltf["images"]),
 meshes=len(gltf["meshes"]),size_bytes=total),indent=2))
