"""Builds Bambu Studio-ready plate files (.3mf) for every project.
Each plate is laid out on the A1 mini's 180 x 180 mm bed. Run: python3 tools_make_plates.py"""
import trimesh, numpy as np, os, json
BED, GAP, MARGIN = 180.0, 6.0, 1.5

def pack(meshes):
    items = []
    for m in meshes:
        m = m.copy(); m.apply_translation(-m.bounds[0])
        if m.extents[0] < m.extents[1] and m.extents[1] <= BED - 2*MARGIN:   # long side along X
            m.apply_transform(trimesh.transformations.rotation_matrix(np.pi/2, [0,0,1])); m.apply_translation(-m.bounds[0])
        items.append(m)
    items.sort(key=lambda m: -m.extents[1])
    x = y = rowh = 0.0; placed = []
    for m in items:
        w, d = m.extents[:2]
        if x > 0 and x + w > BED - 2*MARGIN: x, y, rowh = 0.0, y + rowh + GAP, 0.0
        m.apply_translation([x, y, 0]); placed.append(m); x += w + GAP; rowh = max(rowh, d)
    allb = np.vstack([p.bounds for p in placed]); mn, mx = allb.min(0), allb.max(0)
    size = mx - mn
    assert size[0] <= BED - 2*MARGIN + 1e-6 and size[1] <= BED - 2*MARGIN + 1e-6 and size[2] <= BED, size
    off = np.array([BED/2, BED/2, 0]) - np.array([(mn[0]+mx[0])/2, (mn[1]+mx[1])/2, 0])
    for p in placed: p.apply_translation(off)
    return placed, size

PLATES = {
 "christmas-tree/plates/Tree.3mf":      ["christmas-tree/stl/Christmas_Tree_Snap.stl"],
 "christmas-tree/plates/Tree-Base.3mf": ["christmas-tree/stl/Tree_Base_Snap.stl"],
 "heltec-car-mounts/plates/Dash-Node.3mf":   ["heltec-car-mounts/stl/dash_node_body.stl", "heltec-car-mounts/stl/dash_node_lid.stl"],
 "heltec-car-mounts/plates/Shelf-Brick.3mf": ["heltec-car-mounts/stl/shelf_brick_body.stl", "heltec-car-mounts/stl/shelf_brick_lid.stl", "heltec-car-mounts/stl/shelf_brick_sd_tray.stl"],
 "tidbit-computer/plates/Case.3mf":  ["tidbit-computer/case/stl/tidbit_front.stl", "tidbit-computer/case/stl/tidbit_back.stl", "tidbit-computer/case/stl/tidbit_button_bar.stl"],
 "tidbit-computer/plates/Mouse.3mf": ["tidbit-computer/mouse/stl/tidbit_mouse_base.stl", "tidbit-computer/mouse/stl/tidbit_mouse_top.stl"],
}
K = "tidbit-computer/keyboard/stl/tidbit_keyboard_"
for part in ["top_left", "top_right", "bottom_left", "bottom_right", "bezel_left", "bezel_right"]:
    PLATES[f"tidbit-computer/plates/Keyboard-{part.replace('_','-').title()}.3mf"] = [K + part + ".stl"]
PLATES["tidbit-computer/plates/Keyboard-Keycaps-and-Feet.3mf"] = [K + "cap_1u.stl", K + "cap_1_5u.stl", K + "cap_2u.stl", K + "feet.stl"]
PLATES["tidbit2-computer/plates/Front.3mf"] = ["tidbit2-computer/case/stl/tidbit2_front.stl"]
PLATES["tidbit2-computer/plates/Back.3mf"] = ["tidbit2-computer/case/stl/tidbit2_back.stl"]
PLATES["tidbit2-computer/plates/SD-Holder.3mf"] = ["tidbit2-computer/case/stl/tidbit2_sd_holder.stl"]

report = {}
for out, parts in PLATES.items():
    os.makedirs(os.path.dirname(out), exist_ok=True)
    placed, size = pack([trimesh.load(p) for p in parts])
    scene = trimesh.Scene()
    for p, src in zip(placed, parts): scene.add_geometry(p, node_name=os.path.basename(src)[:-4], geom_name=os.path.basename(src)[:-4])
    scene.export(out)
    report[out] = [round(float(v), 1) for v in size]
    print(out, report[out])
