"""Lays out N copies of a set of parts on one A1 mini plate (bottom-left packing with 90-degree turns).
Keeps 6 mm from the plate edges and leaves the back-right corner clear (the A1 mini parks near it).

Usage: python3 tools_make_x5.py OUT.3mf COPIES part1.stl [part2.stl ...]
Prints how many copies fit if not all of them do.
"""
import sys, itertools, numpy as np, trimesh
BED, EDGE, GAP, CORNER = 180.0, 6.0, 6.0, 30.0

def footprint(m, rot):
    m = m.copy()
    if rot: m.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [0, 0, 1]))
    m.apply_translation(-m.bounds[0]); return m

def overlaps(a, b):
    return not (a[2] + GAP <= b[0] or b[2] + GAP <= a[0] or a[3] + GAP <= b[1] or b[3] + GAP <= a[1])

def pack(parts, rots=(0, 1)):
    lo, hi = EDGE, BED - EDGE
    blocked = [(BED - CORNER, BED - CORNER, BED + GAP, BED + GAP)]      # back-right corner (GAP added by overlaps)
    placed, rects = [], []
    for m in sorted(parts, key=lambda m: -m.extents[0] * m.extents[1]):
        best = None
        for rot in rots:
            f = footprint(m, rot); w, d = f.extents[:2]
            xs = sorted({lo} | {r[2] + GAP for r in rects}); ys = sorted({lo} | {r[3] + GAP for r in rects})
            for y in ys:
                for x in xs:
                    r = (x, y, x + w, y + d)
                    if r[2] > hi or r[3] > hi: continue
                    if any(overlaps(r, o) for o in rects) or any(not (r[2] <= b[0] or r[3] <= b[1]) for b in blocked): continue
                    if best is None or (y, x) < (best[0][1], best[0][0]): best = (r, f)
                    break
        if best is None: return None
        r, f = best; f.apply_translation([r[0], r[1], 0]); placed.append(f); rects.append(r)
    return placed

if __name__ == "__main__":
    out, n, files = sys.argv[1], int(sys.argv[2]), sys.argv[3:]
    base = [trimesh.load(f) for f in files]
    for k in range(n, 0, -1):
        placed = None
        for rots in ((0, 1), (0,), (1,)):                    # free turning, all lengthwise, all crosswise
            placed = pack([m for _ in range(k) for m in base], rots)
            if placed: break
        if placed: break
    sc = trimesh.Scene()
    for i, m in enumerate(placed):
        name = f"{files[i % len(files)].split('/')[-1][:-4]}-{i // len(files) + 1}"
        sc.add_geometry(m, node_name=name, geom_name=name)
    sc.export(out)
    allb = np.vstack([m.bounds for m in placed])
    print(f"{out}: {k} of {n} copies fit; plate area used x {allb[:,0].min():.0f}-{allb[:,0].max():.0f}, y {allb[:,1].min():.0f}-{allb[:,1].max():.0f}")
