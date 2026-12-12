"""Engrave a label (e.g. "V3", "V4", "ESP32") into the outside top of a lid that prints top-face-down.

The text is cut 0.6 mm into the face that sits on the print bed, mirrored so it reads correctly
once the lid is flipped over. It finds the biggest clear spot on that face automatically, away
from the screen window, button flaps and edges.

Usage: python3 tools_label_lid.py lid_in.stl lid_out.stl TEXT [max_height_mm]
"""
import sys, numpy as np, trimesh, manifold3d as m3d
from shapely.geometry import Polygon, MultiPolygon, box
from shapely.ops import unary_union
from shapely import affinity
from matplotlib.textpath import TextPath
from matplotlib.font_manager import FontProperties

DEPTH, MARGIN = 0.6, 1.6

def text_poly(txt, h):
    tp = TextPath((0, 0), txt, size=10, prop=FontProperties(family="DejaVu Sans", weight="bold"))
    rings = [Polygon(r) for r in tp.to_polygons() if len(r) > 2]
    shape = Polygon()
    for r in sorted(rings, key=lambda p: -abs(p.area)):        # even-odd: outlines and counters (holes in A, 4, 0...)
        shape = shape.symmetric_difference(r.buffer(0))
    x0, y0, x1, y1 = shape.bounds
    s = h / (y1 - y0)
    return affinity.translate(affinity.scale(shape, s, s, origin=(x0, y0)), -x0, -y0).buffer(0)

def solid_at(mesh, z):
    p, T = mesh.section(plane_origin=[0, 0, z], plane_normal=[0, 0, 1]).to_2D(np.eye(4))
    return unary_union(p.polygons_full).buffer(0)

def main():
    src, dst, txt = sys.argv[1], sys.argv[2], sys.argv[3]
    hmax = float(sys.argv[4]) if len(sys.argv) > 4 else 9.0
    lid = trimesh.load(src)
    z0 = lid.bounds[0][2]
    # where the face has solid plastic right through the engraving depth (plus backing below it)
    face = solid_at(lid, z0 + 0.15).intersection(solid_at(lid, z0 + DEPTH + 0.5)).buffer(-MARGIN)
    best = None
    for h in np.arange(hmax, 3.4, -0.5):
        t0 = text_poly(txt, h)
        for rot in (0, 90):
            t = affinity.rotate(t0, rot, origin=(0, 0))
            t = affinity.scale(t, 1, -1, origin=(0, 0))                  # mirror: reads right way up after flipping the lid
            tx0, ty0, tx1, ty1 = t.bounds; w, d = tx1 - tx0, ty1 - ty0
            fx0, fy0, fx1, fy1 = face.bounds
            cands = []
            for x in np.arange(fx0, fx1 - w + 1e-6, 0.5):
                for y in np.arange(fy0, fy1 - d + 1e-6, 0.5):
                    if face.contains(box(x, y, x + w, y + d)):
                        cands.append((x, y))
            if cands:
                # put it where it has the most clear room around it
                from shapely.geometry import Point
                x, y = max(cands, key=lambda c: face.boundary.distance(Point(c[0] + w / 2, c[1] + d / 2)))
                best = (h, rot, affinity.translate(t, x - tx0, y - ty0))
                break
        if best: break
    if not best:
        sys.exit(f"No clear spot big enough for '{txt}' on {src}")
    h, rot, t = best
    geoms = t.geoms if isinstance(t, MultiPolygon) else [t]
    cut = None
    for g in geoms:
        from shapely.geometry.polygon import orient
        g = orient(g, 1.0)                                          # outline counter-clockwise, letter holes clockwise
        cs = m3d.CrossSection([np.asarray(g.exterior.coords)[:-1].tolist()] + [np.asarray(r.coords)[:-1].tolist() for r in g.interiors])
        e = cs.extrude(DEPTH + 1.0).translate([0, 0, z0 - 1.0])
        cut = e if cut is None else cut + e
    M = m3d.Manifold(m3d.Mesh(vert_properties=np.asarray(lid.vertices, np.float32), tri_verts=np.asarray(lid.faces, np.uint32)))
    out = M - cut
    mm = out.to_mesh(); res = trimesh.Trimesh(mm.vert_properties[:, :3], mm.tri_verts)
    res.export(dst)
    print(f"{dst}: '{txt}' {h:.1f} mm tall, rot {rot}, at {np.round(t.bounds,1).tolist()}, watertight {res.is_watertight}, "
          f"removed {round(M.volume() - out.volume(), 1)} mm3")

if __name__ == "__main__":
    main()
