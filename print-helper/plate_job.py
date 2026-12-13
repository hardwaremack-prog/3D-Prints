"""Builds one print-ready plate from the Plate Builder's arrangement and slices it.
Run by the Print Helper:  python plate_job.py job.json
job.json: {"label", "fil", "infill", "items": [{"file": local STL, "x": mm, "y": mm, "rot": 0/90/180/270}]}
Each STL has its corner at the origin; x/y put the rotated part's front-left corner on the bed.
"""
import json, os, subprocess, sys
import numpy as np, trimesh

HERE = os.path.dirname(os.path.abspath(__file__))
BED, EDGE = 180.0, 3.0


def main(job_path):
    job = json.load(open(job_path, encoding="utf-8"))
    work = os.path.dirname(os.path.abspath(job_path))
    meshes = []
    for it in job["items"]:
        m = trimesh.load(it["file"], force="mesh")
        rot = int(it.get("rot", 0)) % 360
        if rot:
            m.apply_transform(trimesh.transformations.rotation_matrix(np.radians(rot), [0, 0, 1]))
        m.apply_translation([float(it["x"]), float(it["y"]), 0] - m.bounds[0])
        meshes.append(m)
    plate = trimesh.util.concatenate(meshes)
    lo, hi = plate.bounds
    if lo[0] < EDGE - 0.5 or lo[1] < EDGE - 0.5 or hi[0] > BED - EDGE + 0.5 or hi[1] > BED - EDGE + 0.5 or hi[2] > BED:
        raise SystemExit(f"The parts don't fit on the plate ({lo[:2].round(1)} to {hi[:2].round(1)}).")
    stl = os.path.join(work, "plate.stl")
    plate.export(stl)
    env = dict(os.environ, KEEP_POS="1", OUTDIR=os.path.join(work, "out"), PROF_DIR=os.path.join(HERE, "prof"))
    r = subprocess.run([sys.executable, os.path.join(HERE, "slice_a1mini.py"), stl, job["label"], job["fil"],
                        str(job.get("infill", 20)), "FFFFFF"], cwd=work, env=env, capture_output=True, text=True)
    sys.stdout.write(r.stdout[-3000:])
    if r.returncode:
        sys.stderr.write(r.stderr[-3000:])
        raise SystemExit(r.returncode)


if __name__ == "__main__":
    main(sys.argv[1])
