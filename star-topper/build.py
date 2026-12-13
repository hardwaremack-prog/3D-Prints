"""Star tree topper: big bevelled 5-point star (clear filament) + a sleeve that slides over the top of an
artificial tree. Three parts:
  star   - printed back-face down; light pocket + cover rebate, cable channel and a dovetail slot on the back
  cover  - snaps into the back of the light pocket
  sleeve - tapered tube (tree tip goes in from below) with a dovetail rail that slides up into the star
Run: python3 build.py   (manifold3d, trimesh, numpy). Units mm. Assembled coords: star in the XY plane,
front facing +Z, top point +Y, back face at Z=0.
"""
import os, numpy as np, trimesh, manifold3d as m3d
M = m3d.Manifold; CS = m3d.CrossSection
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "stl"); os.makedirs(OUT, exist_ok=True)

R_TIP, R_IN, SLAB, BEVEL = 84.0, 38.0, 15.0, 26.0          # star: tip radius, notch radius, flat back slab, bevel height
POCKET = (60.0, 33.0, 14.0)                                 # light pocket w x h x depth (from the back)
PY = 4.0                                                    # pocket centre (up from star centre)
REBATE = 2.0; COVER_GAP = 0.2; RB = 3.0                     # cover sits flush in a 2 mm rebate
CH_X, CH_W, CH_D = 20.0, 8.0, 6.0                           # cable channel on the back
DT_TOP_Y, DT_W0, DT_W1, DT_D = -12.0, 12.0, 18.0, 5.5       # dovetail slot: top end, width at surface / at depth, depth
FIT = 0.25
TUBE_OD, BORE_BOT, BORE_TOP, TUBE_L, NECK = 32.0, 26.0, 13.0, 80.0, 3.0

def star_mesh():
    ang = [np.pi / 2 + i * np.pi / 5 for i in range(10)]
    pts = [((R_TIP if i % 2 == 0 else R_IN) * np.cos(a), (R_TIP if i % 2 == 0 else R_IN) * np.sin(a)) for i, a in enumerate(ang)]
    V = [(x, y, 0) for x, y in pts] + [(x, y, SLAB) for x, y in pts] + [(0, 0, 0), (0, 0, SLAB + BEVEL)]
    F = []
    for i in range(10):
        j = (i + 1) % 10; F += [[20, j, i], [i, j, 10 + j], [i, 10 + j, 10 + i], [21, 10 + i, 10 + j]]
    t = trimesh.Trimesh(V, F); t.fix_normals()
    return M(m3d.Mesh(vert_properties=np.asarray(t.vertices, np.float32), tri_verts=np.asarray(t.faces, np.uint32)))

def rrect(w, h, r):
    return CS.square([w - 2 * r, h - 2 * r], center=True).offset(r, m3d.JoinType.Round)

def box(x0, y0, z0, x1, y1, z1): return M.cube([x1 - x0, y1 - y0, z1 - z0]).translate([x0, y0, z0])

def dovetail(w0, w1, d, y0, y1):
    """Trapezoid prism: width w0 at z=0 widening to w1 at z=d, running along Y from y0 to y1."""
    cs = CS([[(-w0 / 2, 0), (w0 / 2, 0), (w1 / 2, d), (-w1 / 2, d)]])   # in XY: x across, y = depth
    return _dt(cs, y0, y1)

def _dt(cs, y0, y1):
    m = cs.extrude(y1 - y0)                 # profile in XY (y=depth), length along +Z
    m = m.rotate([90, 0, 0])                # length now along -Y, depth along +Z
    return m.translate([0, y1, 0])

# ---------------- star ----------------
star = star_mesh()
star -= rrect(*POCKET[:2], RB).extrude(POCKET[2] + 1).translate([0, PY, -1])
star -= rrect(POCKET[0] + 6, POCKET[1] + 6, RB + 3).extrude(REBATE + 1).translate([0, PY, -1])
star -= box(CH_X - CH_W / 2, -80, -1, CH_X + CH_W / 2, PY - POCKET[1] / 2 + 2, CH_D)     # cable channel
slot = dovetail(DT_W0, DT_W1, DT_D, -60, DT_TOP_Y)                                          # open at the bottom notch
star -= slot.translate([0, 0, -0.01]) + box(-DT_W0 / 2, -60, -1, DT_W0 / 2, DT_TOP_Y, 0.01)

# ---------------- cover ----------------
cw, ch = POCKET[0] + 6 - 2 * COVER_GAP, POCKET[1] + 6 - 2 * COVER_GAP
cover = rrect(cw, ch, RB + 3 - COVER_GAP).extrude(REBATE)
lip = rrect(POCKET[0] - 2 * COVER_GAP, POCKET[1] - 2 * COVER_GAP, RB - COVER_GAP).extrude(2.0) - \
      rrect(POCKET[0] - 2 * COVER_GAP - 3.2, POCKET[1] - 2 * COVER_GAP - 3.2, max(RB - COVER_GAP - 1.6, 0.5)).extrude(2.0)
cover += lip.translate([0, 0, REBATE])
for sx in (1, -1):                                          # friction bumps on the lip's long sides
    cover += M.cylinder(14, 0.35, 0.35, 16).rotate([0, 90, 0]).translate([-7, sx * (POCKET[1] / 2 - COVER_GAP), REBATE + 1.2])
cover -= box(-6, -ch / 2 - 1, -1, 6, -ch / 2 + 2.5, 1.0)    # finger notch to pry it out
cover -= box(CH_X - CH_W / 2, -ch / 2 - 1, -1, CH_X + CH_W / 2, -POCKET[1] / 2 + 2, REBATE + 3)   # cable passes out here
# (cover is modelled outer face at z=0, lip pointing +z: print as is)

# ---------------- sleeve ----------------
zc = -NECK - TUBE_OD / 2                                     # tube centre behind the star
ybot = DT_TOP_Y - 0.4 - TUBE_L          # tube top end flush with the rail end, so the rail starts ON the bed when printed
tube = M.cylinder(TUBE_L, TUBE_OD / 2, TUBE_OD / 2, 64)
bore = M.cylinder(TUBE_L + 0.02, BORE_BOT / 2, BORE_TOP / 2, 64).translate([0, 0, -0.01])
grip = M()
for k in range(3):                                           # flex slits at the open end
    grip += box(-0.8, 0, -1, 0.8, TUBE_OD, 28).rotate([0, 0, 120 * k + 90])
groove = M.cylinder(5, TUBE_OD / 2 + 1, TUBE_OD / 2 + 1, 64) - M.cylinder(5, TUBE_OD / 2 - 0.8, TUBE_OD / 2 - 0.8, 64)
sleeve_v = (tube - bore - grip - groove.translate([0, 0, 12]))          # built along +Z, open (wide) end at z=0
# place along the star's -Y, tube axis = Y, wide end at the bottom
sleeve = sleeve_v.rotate([-90, 0, 0]).translate([0, ybot, zc])  # rotate z->y
RAIL_BOT = -R_IN - 14                                       # rail runs from just below the notch up to the slot end
rail = dovetail(DT_W0 - 2 * FIT, DT_W1 - 2 * FIT, DT_D - FIT, RAIL_BOT, DT_TOP_Y - 0.4)
neck = box(-(DT_W0 - 2 * FIT) / 2, RAIL_BOT, zc, (DT_W0 - 2 * FIT) / 2, DT_TOP_Y - 0.4, 0.0)
sleeve = sleeve + rail + neck
sleeve -= M.cylinder(TUBE_L + 0.02, BORE_BOT / 2, BORE_TOP / 2, 64).translate([0, 0, -0.01]).rotate([-90, 0, 0]).translate([0, ybot, zc])

def save(m, name, to_print=None):
    mm = m.to_mesh(); t = trimesh.Trimesh(mm.vert_properties[:, :3], mm.tri_verts)
    if to_print is not None: t.apply_transform(to_print)
    t.apply_translation([-(t.bounds[0][0] + t.bounds[1][0]) / 2, -(t.bounds[0][1] + t.bounds[1][1]) / 2, -t.bounds[0][2]])
    t.export(os.path.join(OUT, name)); return t

ts = save(star, "Star-Topper-star.stl")
tc = save(cover, "Star-Topper-cover.stl")
# sleeve prints standing on its open end: assembled -Y becomes print -Z
tv = save(sleeve, "Star-Topper-sleeve.stl", trimesh.transformations.rotation_matrix(-np.pi / 2, [1, 0, 0]))
asm = star + sleeve
print("star", ts.extents.round(1), ts.is_watertight, round(ts.volume / 1000, 1), "cm3")
print("cover", tc.extents.round(1), tc.is_watertight, "| sleeve", tv.extents.round(1), tv.is_watertight)
print("star/sleeve overlap", round((star ^ sleeve).volume(), 2), "mm3; sleeve bottom", round(ybot, 1), "star notch", -R_IN)
mm = asm.to_mesh(); trimesh.Trimesh(mm.vert_properties[:, :3], mm.tri_verts).export(os.path.join(OUT, "Star-Topper-assembled-preview.stl"))
