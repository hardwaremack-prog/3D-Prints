"""Data for the Plate Builder (in the Print Helper): every single-set plate's parts as STL files
plus its size, print time and filament, so plates can be mixed and arranged in the browser.

Usage: python3 tools_builder_data.py      -> builder/parts.json + builder/parts/*.stl
"""
import json, os, re, zipfile
import trimesh

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "builder")
# infill that reproduces each plate's print-ready file (found by tools_fill_plate.py); others use 20 %
INFILL = {"Tidbit-Case-v1.4": 15, "Tidbit-Case-Front-v1.3": 15, "Tidbit-Case-Back-v1.4": 15}   # the rest matched 20 %
SPECIAL = {"greenworks-80v-fan", "blb479-fan"}   # own print profile (5 walls, 40 %, supports): can't share a plate


def stats(path):
    info = zipfile.ZipFile(os.path.join(ROOT, path)).read("Metadata/slice_info.config").decode()
    return int(re.search(r'prediction" value="(\d+)', info).group(1)), float(re.search(r'weight" value="([\d.]+)', info).group(1))


def main():
    os.makedirs(os.path.join(OUT, "parts"), exist_ok=True)
    pj = json.load(open(os.path.join(ROOT, "projects.json")))
    items = []
    for p in pj["projects"]:
        for pl in p.get("plates", []):
            sd = pl.get("sd") or {}
            if not sd or re.search(r"on one plate|Fill the plate", pl["label"]) or p["id"] in SPECIAL:
                continue
            base = os.path.basename(sd.get("PLA") or sd["PETG"]).rsplit("-", 2)[0]
            sc = trimesh.load(os.path.join(ROOT, pl["path"]))
            meshes = sc.dump() if isinstance(sc, trimesh.Scene) else [sc]
            parts = []
            for i, m in enumerate(meshes):
                m = m.copy(); m.apply_translation(-m.bounds[0])          # corner at the origin, on the bed
                f = f"builder/parts/{base}-{i + 1}.stl"
                m.export(os.path.join(ROOT, f))
                w, d, h = (round(float(v), 1) for v in m.extents)
                parts.append({"stl": f, "w": w, "d": d, "h": h})
            st = {k: stats(v) for k, v in sd.items()}
            items.append({
                "id": base, "project": p["name"], "projectId": p["id"], "label": pl["label"], "parts": parts,
                "fil": sorted(sd), "infill": INFILL.get(base, 20),
                "minutes": {k: round(v[0] / 60) for k, v in st.items()},
                "grams": {k: round(v[1], 1) for k, v in st.items()},
                "verified": bool(p.get("verified")),
            })
            print(f"{base}: {len(parts)} part(s), " + ", ".join(f"{q['w']}x{q['d']}x{q['h']}" for q in parts))
    json.dump({"bed": 180, "edge": 6, "gap": 6, "corner": 30, "items": items},
              open(os.path.join(OUT, "parts.json"), "w"), indent=1)
    print(len(items), "plates")


if __name__ == "__main__":
    main()
