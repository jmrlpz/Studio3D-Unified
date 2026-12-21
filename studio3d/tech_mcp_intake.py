"""Bind names from a trusted, read-only Blender MCP snapshot; never runs a tool or edits a scene."""
from .base import require, stamp


def bind_roles(scene_info, selections, *, source_sha256):
    """Turn explicit selections into a reviewable manifest, not inferred geometry.

    selections maps a caller-chosen role to {"name": chosen native object name,
    "reply": project_scene_items result}. A truncated result is not proof of
    uniqueness. A live MCP snapshot does not itself attest a disk hash; the
    orchestrator must independently hash a scoped source and verify a native reopen.
    """
    require(isinstance(scene_info,dict) and isinstance(scene_info.get('name'),str)
            and type(scene_info.get('object_count')) is int and scene_info['object_count']>=1,
            'Scene summary is absent; confirm the scoped Blender session')
    require(isinstance(source_sha256,str) and len(source_sha256)==64 and
            all(ch in '0123456789abcdef' for ch in source_sha256),'Supply the independently measured source SHA-256')
    require(isinstance(selections,dict) and 1<=len(selections)<=12,'Select 1–12 explicit object roles')
    names={}
    for role,s in sorted(selections.items()):
        require(isinstance(s,dict) and set(s)=={'name','reply'} and
                isinstance(s['name'],str) and bool(s['name'].strip()),'Choose a named object for '+role)
        r=s['reply']
        require(isinstance(r,dict) and isinstance(r.get('items'),list) and type(r.get('total')) is int,
                'Missing item result for '+role)
        require(0<=r['total']<=50 and len(r['items'])==r['total'],
                'Item result is truncated; narrow your query for '+role)
        found=[i for i in r['items'] if isinstance(i,dict) and i.get('kind')=='object' and i.get('name')==s['name']]
        require(len(found)==1,'Use exact visible object name for '+role)
        names[role]=s['name']
    require(len(set(names.values()))==len(names),'Do not reuse one object for multiple roles')
    return dict(format='studio3d.readonly-role-intake.v1',scene_name=scene_info['name'],
                scene_object_count=scene_info['object_count'],source_sha256=source_sha256,
                roles=names,snapshot_sha256=stamp({'scene':scene_info,'selections':selections}),
                status='names_only_requires_native_recheck')
