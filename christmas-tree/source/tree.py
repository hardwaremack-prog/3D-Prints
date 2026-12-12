import numpy as np, trimesh, manifold3d as m3d, sys

OUT = sys.argv[1]
H = 178.0          # tree height (A1 mini build height is 180)
RB = 82.0          # star point radius at bottom
RATIO = 0.70       # valley/point radius
NPTS = 8
TWIST = np.radians(80)
TIERS = 5
WALL = 1.5         # horizontal wall thickness
DZ = 0.5

def star(ro, ri, rot):
    a = np.arange(2*NPTS) * np.pi/NPTS + rot
    r = np.where(np.arange(2*NPTS) % 2 == 0, ro, ri)
    return np.c_[r*np.cos(a), r*np.sin(a)]

def mitre_offset(p, d):
    # inward offset of a CCW polygon by distance d, keeping vertex count
    n = len(p); out = np.zeros_like(p)
    for i in range(n):
        a, b, c = p[i-1], p[i], p[(i+1) % n]
        e1 = (b-a)/np.linalg.norm(b-a); e2 = (c-b)/np.linalg.norm(c-b)
        n1 = np.array([-e1[1], e1[0]]); n2 = np.array([-e2[1], e2[0]])  # inward normals (CCW)
        bis = n1 + n2; bis /= np.linalg.norm(bis)
        out[i] = b + bis * d / max(np.dot(bis, n1), 0.05)
    return out

def tier_f(z):
    if z >= H*0.86: return 0.8 + 0.0*z
    tz = H*0.86/TIERS
    ph = (z % tz)/tz
    if ph < 0.56: return 1 - 0.2*ph/0.56
    return 0.8 + 0.2*(ph-0.56)/0.44

def radius(z):
    env = RB*(1 - z/H)
    return env*tier_f(z)

def loft(rings, zs, apex=0.0):
    n = len(rings[0]); V = []; F = []
    for r, z in zip(rings, zs):
        V += [[x, y, z] for x, y in r]
    for k in range(len(rings)-1):
        for i in range(n):
            a = k*n+i; b = k*n+(i+1) % n; c = (k+1)*n+(i+1) % n; d = (k+1)*n+i
            F += [[a, b, c], [a, c, d]]
    # caps
    c0 = len(V); V.append([0, 0, zs[0]])
    c1 = len(V); V.append([0, 0, zs[-1]+apex])
    L = (len(rings)-1)*n
    for i in range(n):
        F.append([c0, (i+1) % n, i])
        F.append([c1, L+i, L+(i+1) % n])
    m = trimesh.Trimesh(V, F, process=True)
    if m.volume < 0: m.invert()
    return m

def to_manifold(m):
    return m3d.Manifold(m3d.Mesh(vert_properties=np.asarray(m.vertices, np.float32),
                                 tri_verts=np.asarray(m.faces, np.uint32)))

def from_manifold(M):
    mm = M.to_mesh()
    return trimesh.Trimesh(mm.vert_properties[:, :3], mm.tri_verts)

# outer
zs = np.arange(0, H-1.5+1e-9, DZ).tolist() + [H]
outer = []
for z in zs:
    r = max(radius(z), 0.8) if z < H else 0.6
    outer.append(star(r, r*RATIO, TWIST*z/H))
outer_m = loft(outer, zs)

# inner (stop where the star gets too small to hollow cleanly)
zi = [-1.0] + [z for z in np.arange(0, H, DZ) if radius(z) > 14]
inner = []
for z in zi:
    zz = max(z, 0); r = radius(zz)
    inner.append(mitre_offset(star(r, r*RATIO, TWIST*zz/H), WALL))
inner_m = loft(inner, zi, apex=14.0)

tree = to_manifold(outer_m) - to_manifold(inner_m)
tm = from_manifold(tree)
tm.export(OUT)

# report what the base needs to know
inner0 = inner[1]
rv = np.min(np.linalg.norm(np.array([mitre_offset(star(radius(z), radius(z)*RATIO, 0), WALL) for z in np.arange(0, 9, .5)]), axis=2))
print("tree bbox", tm.bounds.round(2), "watertight", tm.is_watertight, "vol cm3", round(tm.volume/1000, 1))
print("min inner valley radius z0..8:", round(rv, 2))
print("inner solid top z:", zi[-1])
n = tm.face_normals
down = n[:, 2] < -0.01
cz = tm.triangles_center[:, 2]
mask = down & (cz > 0.2)
print('downfacing area by angle'); ang = np.degrees(np.arccos(np.clip(-n[mask, 2], -1, 1)))  # 0 = flat ceiling
print("worst overhang from vertical (deg):", round(90-ang.min(), 1) if mask.any() else None)

import collections
a=90-ang
for lo in (40,45,50,60,90):
    print(lo, round(tm.area_faces[mask][a>lo].sum(),1))
