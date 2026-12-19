"""Builds every Shelf Case plate (.3mf) and slices it for the A1 mini in PLA and PETG. Run from the repo root
after shelf-case/build.py:  python3 shelf-case/make_plates.py     (needs prusa-slicer)"""
import os, re, subprocess, sys, numpy as np, trimesh
from concurrent.futures import ThreadPoolExecutor
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); W = "/tmp/shelf-plates"; os.makedirs(W, exist_ok=True)
M = {n: trimesh.load(f"{ROOT}/shelf-case/stl/Shelf-Case-{n}.stl") for n in ("base", "lid", "SD-cap")}
def rows(*rs, gap=6.0, gy=6.0):                      # rows of part names, whole layout centred on the 180 mm bed
    out = []; y = 0
    for r in rs:
        x = 0
        for n in r:
            m = M[n].copy(); m.apply_translation(-m.bounds[0] + [x, y, 0]); out.append((n, m)); x += m.extents[0] + gap
        y = max(m.bounds[1][1] for _, m in out) + gy
    b = np.vstack([m.bounds for _, m in out]); off = [90 - (b[:,0].min()+b[:,0].max())/2, 90 - (b[:,1].min()+b[:,1].max())/2, 0]
    for _, m in out: m.apply_translation(off)
    b = np.vstack([m.bounds for _, m in out]); assert b[:,:2].min() > 1.4 and b[:,:2].max() < 178.6, b
    return out
P = {"Shelf-Case": rows(["base", "lid", "SD-cap"]), "Shelf-Case-lid-and-cap": rows(["lid", "SD-cap"]), "Shelf-Case-lid-only": rows(["lid"]),
     "Shelf-Case-SD-cap-only": rows(["SD-cap"]), "Shelf-Case-base-only": rows(["base"]),
     "Shelf-Case-x2": rows(["base", "lid", "SD-cap"], ["base", "lid", "SD-cap"]),
     "Shelf-Case-x3": rows(["base"]*3, ["lid"]*3, ["SD-cap"]*3, gap=3.5, gy=8.0)}
COMMON = dict(KEEP_POS="1", FIRST_SPEED="25", FIRST_WIDTH="0.55", RETRACT_MIN_TRAVEL="0.5", PROF_DIR=f"{ROOT}/print-helper/prof/", OUTDIR=f"{ROOT}/shelf-case/print-ready")
FIL = {"PLA": dict(FIRST_TEMP_ADD="5"), "PETG": dict(FIRST_TEMP_ADD="10", BODY_TEMP_ADD="-15", RETRACT="1.6", RETRACT_LIFT="0", EXT_PERIM_SPEED="60")}
def job(a):
    name, fil = a; d = f"{W}/{name}-{fil}"; os.makedirs(d, exist_ok=True)
    trimesh.util.concatenate([m for _, m in P[name]]).export(f"{d}/in.stl")
    r = subprocess.run([sys.executable, f"{ROOT}/tools_slice_a1mini.py", f"{d}/in.stl", name, fil, "20", "9FC3E8"], cwd=d, env=dict(os.environ, **COMMON, **FIL[fil]), capture_output=True, text=True)
    assert r.returncode == 0, r.stdout[-500:] + r.stderr[-1500:]
    return r.stdout.splitlines()[0]
for name, parts in P.items():
    sc = trimesh.Scene(); k = {}
    for n, m in parts:
        k[n] = k.get(n, 0) + 1; nm = f"Shelf-Case-{n}" + (f"-{k[n]}" if name[-2:] in ("x2", "x3") else ""); sc.add_geometry(m, node_name=nm, geom_name=nm)
    sc.export(f"{ROOT}/shelf-case/plates/{name}.3mf")
with ThreadPoolExecutor(2) as ex:
    for l in ex.map(job, [(n, f) for n in P for f in FIL]): print(l, flush=True)
