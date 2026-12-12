"""Give every change entry in projects.json an exact time (Detroit time), taken from the git
commit that first added it. Entries that already have a "time" are left alone.
Also sets "updated_time" to the newest of them. Run from the repo root."""
import json, subprocess
from datetime import datetime
from zoneinfo import ZoneInfo
ET = ZoneInfo("America/Detroit")
P = "projects.json"
raw = open(P).read(); d = json.loads(raw)
def first_commit_time(snippet):
    out = subprocess.run(["git", "log", "-S", snippet, "--format=%cI", "--reverse", "--", P],
                         capture_output=True, text=True).stdout.split()
    return out[0] if out else None
def et(iso):
    return datetime.fromisoformat(iso).astimezone(ET).isoformat(timespec="minutes")
newest = None
for pr in d["projects"]:
    for c in pr["changes"]:
        if not c.get("time"):
            t = first_commit_time(json.dumps(c["text"], ensure_ascii=True)[1:61])
            c["time"] = et(t) if t else et(datetime.now(ET).isoformat())
        if newest is None or c["time"] > newest: newest = c["time"]
for m in d.get("missing", []):
    pass
d["updated_time"] = newest
d["updated"] = newest[:10]
out = json.dumps(d, indent=2, ensure_ascii=True)
if out != raw:
    open(P, "w").write(out); print("stamped; newest", newest)
else:
    print("nothing to stamp")
