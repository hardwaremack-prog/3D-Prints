import numpy as np, trimesh, manifold3d as m3d
M = m3d.Manifold; CS = m3d.CrossSection
exec(open('tree.py').read().split('# outer')[0].replace("OUT = sys.argv[1]", ""))
PH, RP, DA = 8.0, 56.0, 5.0
pins = [(RP*np.cos(np.radians(b+DA)), RP*np.sin(np.radians(b+DA))) for b in (90, 270)]

# ---------- tree ----------
zs = np.arange(0, H-1.5+1e-9, DZ).tolist() + [H]
outer = [star(max(radius(z), .8) if z < H else .6, (max(radius(z), .8) if z < H else .6)*RATIO, TWIST*z/H) for z in zs]
zi = [-1.0] + [z for z in np.arange(0, H, DZ) if radius(z) > 14]
inner = [mitre_offset(star(radius(max(z, 0)), radius(max(z, 0))*RATIO, TWIST*max(z, 0)/H), WALL) for z in zi]
T_out = to_manifold(loft(outer, zs)); T_in = to_manifold(loft(inner, zi, apex=14.0))
tree = T_out - T_in
for x, y in pins:
    plug = M.cylinder(PH, 8, 8, 48).translate([x, y, 0]) ^ T_out
    tree = (tree + plug) - M.cylinder(PH+2, 3.25, 3.25, 48).translate([x, y, -1])
    tree -= M.cylinder(0.6, 3.85, 3.25, 48).translate([x, y, 0])      # entry chamfer
# ---------- base ----------
W, D, HB, FLOOR, PW, PD, CR = 176.0, 168.0, 38.0, 2.4, 150.0, 96.0, 10.0
def rrect(w, d, r): return CS.square([w-2*r, d-2*r], center=True).offset(r, m3d.JoinType.Round)
base = rrect(W, D, CR).extrude(HB)
g = rrect(W+2, D+2, CR).extrude(1.6) - rrect(W-2.4, D-2.4, CR-1.2).extrude(1.6)
base -= g.translate([0, 0, HB/2-0.8])
base -= rrect(PW, PD, 3).extrude(HB).translate([0, 0, FLOOR])
for sx in (1, -1):
    L = (W-PW)/2 + 6; x0 = PW/2 - 3 if sx > 0 else -W/2 - 3
    base -= M.cube([L, 16, HB]).translate([x0, -8, 14]) + M.cylinder(L, 8, 8, 48).rotate([0, 90, 0]).translate([x0, 0, 14])
for x in np.arange(-60, 61, 20):
    for y in (-33, 33):
        base -= M.cylinder(FLOOR+2, 2.0, 2.0, 24).translate([x, y, -1])
# split snap pins, rooted 6 mm down in a well so the prongs flex without cracking
ROOT = HB - 6
for x, y in pins:
    base -= M.cylinder(7, 4.6, 4.6, 48).translate([x, y, ROOT])
    pin = M.cylinder(HB+PH+0.25-ROOT, 3.0, 3.0, 48).translate([0, 0, ROOT]) \
        + M.cylinder(0.8, 3.0, 3.45, 48).translate([0, 0, HB+PH+0.25]) \
        + M.cylinder(2.3, 3.45, 2.3, 48).translate([0, 0, HB+PH+1.05])        # v4.2: gentle 0.2 mm catch ramp, releases with a firm pull
    pin += M.cylinder(1.2, 4.0, 3.0, 48).translate([0, 0, ROOT])           # root fillet
    pin -= M.cube([2.2, 10, 12.5], center=False).translate([-1.1, -5, HB+PH+3.4-12.5])   # wider slot = softer prongs
    a = np.degrees(np.arctan2(y, x))
    base += pin.rotate([0, 0, a]).translate([x, y, 0])                      # slot runs radially

def out(m, name):
    mm = m.to_mesh(); t = trimesh.Trimesh(mm.vert_properties[:, :3], mm.tri_verts)
    t.export(f"{name}.stl"); t.export(f"{name}.3mf")
    print(name, t.bounds.round(1).tolist(), "watertight", t.is_watertight, round(t.volume/1000, 1), "cm3")
    return t
tt = out(tree, "Christmas_Tree_Snap"); bb = out(base, "Tree_Base_Snap")
# assembly interference check
tA = tree.translate([0, 0, HB])
print("tree/base overlap mm3:", round((tA ^ base).volume(), 3))
