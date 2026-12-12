"""Writes CHANGELOG.md into each project folder from projects.json. Run: python3 tools_make_changelogs.py"""
import json
d = json.load(open("projects.json"))
for p in d["projects"]:
    v = p.get("verified")
    lines = [f"# {p['name']}: change log", "", p["tagline"], ""]
    if v: lines += [f"**✓ Verified working on the A1 mini** ({v['date']}): {v['note']}", ""]
    lines += [f"Page: https://hardwaremack-prog.github.io/3D-Prints/changelog.html?p={p['id']}", ""]
    for c in p["changes"]:
        when = c["time"].replace("T", " ")[:16] + " ET" if c.get("time") else c["date"]
        lines += [f"## {c['version']} ({when})", "", c["text"], ""]
    open(f"{p['folder']}/CHANGELOG.md", "w").write("\n".join(lines))
    print("wrote", p["folder"] + "/CHANGELOG.md")
