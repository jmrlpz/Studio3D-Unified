"""Meter-scale, open-bore formed surrounds built on the existing shell topology."""
from math import cos, isfinite, pi, sin
from .shellcraft import angular_shell


def formed_surround(sections, *, segments=96):
    """Return (vertices, quads, face roles) for a connected solid collar.

    Sections are (z, outer_x, outer_y, outer_n, inner_x, inner_y, inner_n)
    with *half* widths/heights and exponent n (2=ellipse, 4-8=squarer).
    Supply strictly increasing section heights in metres. A round bore can
    flare or taper independently of the external body. The end rims are solid
    annular webs, not caps across the bore. Near-sharp corners require more
    segments. This is not a constant sheet thickness or fabrication solver.
    """
    if type(segments) is not int or not 32 <= segments <= 512 or segments % 4:
        raise ValueError("Use 32..512 angular segments, a multiple of four")
    if not isinstance(sections, (list, tuple)) or not 3 <= len(sections) <= 64:
        raise ValueError("Use 3..64 ordered cross sections")
    for row in sections:
        if (not isinstance(row, (list, tuple)) or len(row) != 7 or
                any(type(x) not in (int, float) or not isfinite(x) or abs(x) > 100
                    for x in row)):
            raise ValueError("Each section requires seven finite bounded values")
        _, ax, ay, n, bx, by, m = row
        if not (ax-bx >= 1e-5 and ay-by >= 1e-5 and min(bx,by) >= 1e-5 and 2 <= m <= n <= 8):
            raise ValueError("Require nested half extents and outer exponent >= inner exponent (2..8)")
    if any(a[0]+1e-5 > b[0] for a,b in zip(sections,sections[1:])):
        raise ValueError("Sections must increase by at least 10 micrometres in Z")
    rows = len(sections)-1

    def point(theta, u, inner):
        # angular_shell samples exactly rows+1 authored elevations.
        z, ax, ay, n, bx, by, m = sections[round(u*rows)]
        if inner:
            ax, ay, n = bx, by, m
        c,s = cos(theta),sin(theta)
        radius = ((abs(c)/ax)**n+(abs(s)/ay)**n)**(-1/n)
        return (radius*c,radius*s,z)

    return angular_shell([2*pi*i/segments for i in range(segments)], rows,
        lambda th,u: point(th,u,False),lambda th,u: point(th,u,True),
        lambda th: 0,lambda th: 1,periodic=True,
        finish=lambda side,_a,_b:side,rim_steps=1)


def new_blender_surround(name, sections, *, segments=96):
    """Create an unlinked Blender mesh object with named face sets. No operators."""
    import bpy
    verts,faces,roles = formed_surround(sections,segments=segments)
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    attr = mesh.attributes.new("surface_role","INT","FACE")
    role_ids = dict(outside=0,inside=1,top=2,bottom=3)
    attr.data.foreach_set("value",[role_ids[r] for r in roles])
    obj = bpy.data.objects.new(name,mesh)
    obj["surface_role_legend"] = "0 outside, 1 bore, 2 top rim, 3 bottom rim"
    # Sections and coordinates can be regenerated or modified in the native mesh.
    obj["formed_sections"] = [float(x) for row in sections for x in row]
    obj["formed_segments"] = segments
    return obj
