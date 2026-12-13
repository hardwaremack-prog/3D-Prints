"""Makes "Fill the plate" versions: as many copies of a plate's parts as fit on the A1 mini,
sliced into one print-ready job (PLA and PETG), and adds them to projects.json under the original.

Usage: python3 tools_fill_plate.py [project-id ...]     (no ids: every project)
Needs prusa-slicer and prof/machine_start_gcode.gcode + prof/machine_end_gcode.gcode
(Bambu Studio's "Bambu Lab A1 mini 0.4 nozzle template" G-code).

Skips plates that already have a multi-copy version, plates whose parts only fit once,
and long prints (over MAX_HOURS for the full plate).
"""
import json, os, re, subprocess, sys, zipfile
import numpy as np, trimesh
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tools_make_x5 import pack

ROOT = os.path.dirname(os.path.abspath(__file__))
WORK = os.environ.get("FILL_WORK", "/tmp/fill-plate")
MAX_COPIES, MAX_HOURS = 12, 10
SLICER = os.path.join(ROOT, "tools_slice_a1mini.py")


def parts_of(plate_path):
    sc = trimesh.load(os.path.join(ROOT, plate_path))
    meshes = sc.dump() if isinstance(sc, trimesh.Scene) else [sc]
    out = []
    for m in meshes:
        m = m.copy(); m.apply_translation([0, 0, -m.bounds[0][2]]); out.append(m)
    return out


def most_copies(parts):
    for k in range(MAX_COPIES, 1, -1):
        for rots in ((0, 1), (0,), (1,)):
            placed = pack([m for _ in range(k) for m in parts], rots)
            if placed:
                return k, placed
    return 1, None


def slice_one(stl, label, fil, infill):
    os.makedirs(WORK, exist_ok=True)
    env = dict(os.environ, OUTDIR=os.path.join(WORK, "out"))
    r = subprocess.run([sys.executable, SLICER, stl, label, fil, str(infill), "FFFFFF"], cwd=WORK, env=env,
                       capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(r.stderr[-800:])
    out = os.path.join(WORK, "out", f"{label}-{fil}-A1mini.gcode.3mf")
    info = zipfile.ZipFile(out).read("Metadata/slice_info.config").decode()
    secs = int(re.search(r'prediction" value="(\d+)', info).group(1))
    grams = float(re.search(r'weight" value="([\d.]+)', info).group(1))
    return out, secs, grams


def file_stats(path):
    info = zipfile.ZipFile(os.path.join(ROOT, path)).read("Metadata/slice_info.config").decode()
    return int(re.search(r'prediction" value="(\d+)', info).group(1)), float(re.search(r'weight" value="([\d.]+)', info).group(1))


def nice_time(secs):
    h, m = divmod(round(secs / 60), 60)
    return f"{h} h {m} min" if h else f"{m} min"


def find_infill(stl, base, ref_path, fil):
    """The original file doesn't record its infill: pick the one that reproduces its weight."""
    _, ref_g = file_stats(ref_path)
    best = None
    for inf in (20, 15, 12, 25, 10, 30, 40):
        _, _, g = slice_one(stl, f"{base}-probe{inf}", fil, inf)
        err = abs(g - ref_g) / ref_g
        if best is None or err < best[1]:
            best = (inf, err)
        if err < 0.02:
            break
    return best[0], best[1]


def main(ids):
    os.makedirs(WORK, exist_ok=True)
    os.makedirs(os.path.join(WORK, "prof"), exist_ok=True)
    for f in ("machine_start_gcode.gcode", "machine_end_gcode.gcode"):
        src, dst = os.path.join(ROOT, "prof", f), os.path.join(WORK, "prof", f)
        if not os.path.exists(dst):
            os.symlink(src, dst)
    pj_path = os.path.join(ROOT, "projects.json")
    pj = json.load(open(pj_path))
    for p in pj["projects"]:
        if ids and p["id"] not in ids:
            continue
        plates = p.get("plates", [])
        has_multi = any(re.search(r"\b\d+ \w+ on one plate|Fill the plate", pl["label"]) for pl in plates)
        new = []
        for pl in plates:
            sd = pl.get("sd") or {}
            if has_multi or "PLA" not in sd or "Fill the plate" in pl["label"]:
                continue
            parts = parts_of(pl["path"])
            k, placed = most_copies(parts)
            if k < 2:
                print(f"{p['id']} / {pl['label']}: fits once, skipped"); continue
            ref_secs, _ = file_stats(sd["PLA"])
            if ref_secs * k / 3600 > MAX_HOURS:
                print(f"{p['id']} / {pl['label']}: {k} copies would take over {MAX_HOURS} h, skipped"); continue
            base = os.path.basename(sd["PLA"]).replace("-PLA-A1mini.gcode.3mf", "")
            single = os.path.join(WORK, base + ".stl")
            trimesh.util.concatenate(parts).export(single)
            infill, err = find_infill(single, base, sd["PLA"], "PLA")
            label = f"{base}-x{k}"
            stl = os.path.join(WORK, label + ".stl")
            trimesh.util.concatenate(placed).export(stl)
            folder = os.path.dirname(os.path.dirname(sd["PLA"]))
            sc = trimesh.Scene()
            for i, m in enumerate(placed):
                sc.add_geometry(m, node_name=f"{label}-{i + 1}", geom_name=f"{label}-{i + 1}")
            plate_out = os.path.join(folder, "plates", os.path.basename(pl["path"]).replace(".3mf", f"-x{k}.3mf"))
            sc.export(os.path.join(ROOT, plate_out))
            entry = {"label": f"Fill the plate: {k} × {pl['label']}", "path": plate_out, "sd": {}}
            stats = {}
            for fil in ("PLA", "PETG"):
                if fil not in sd:
                    continue
                out, secs, grams = slice_one(stl, label, fil, infill)
                dest = os.path.join(folder, "print-ready", os.path.basename(out))
                os.replace(out, os.path.join(ROOT, dest))
                entry["sd"][fil] = dest
                stats[fil] = (secs, grams)
            s_pla = stats.get("PLA") or stats["PETG"]
            entry["note"] = f"{k} at once, one job: ~{nice_time(s_pla[0])}, {s_pla[1]:.0f} g"
            new.append((pl, entry))
            print(f"{p['id']} / {pl['label']}: {k} copies, infill {infill}% (weight match {err:.1%}), "
                  f"PLA {nice_time(stats['PLA'][0])} {stats['PLA'][1]:.0f} g")
        for pl, entry in new:
            plates.insert(plates.index(pl) + 1, entry)
    json.dump(pj, open(pj_path, "w"), indent=2, ensure_ascii=True)
    open(pj_path, "a").write("\n")


if __name__ == "__main__":
    main(sys.argv[1:])
