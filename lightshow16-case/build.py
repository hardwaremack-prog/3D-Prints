"""LightShow16 display case: 38-pin ESP32 NodeMCU (USB-C) with 16 x 5 mm LEDs in a ring on the lid.
Two parts that snap together:
  base  - tray with end ledges the board rests on, side fences, USB-C opening
  cover - lid with 16 LED holes (9 along the GPIO 23..4 side, 7 along the GPIO 13..32 side),
          EN/BOOT pen holes, a bar that holds the board down, and "LightShow16" engraved on top
Run: python3 build.py   (needs manifold3d, trimesh, numpy, shapely, matplotlib)
All sizes mm. Board: X along its length (USB-C at +X), +Y = the GPIO 23/22/21... header.
"""
import os, json, numpy as np, trimesh, manifold3d as m3d
M = m3d.Manifold
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "stl"); os.makedirs(OUT, exist_ok=True)

# ---- board (38-pin ESP32 NodeMCU, USB-C) ----
BL, BW, BT = 55.0, 28.2, 1.6
PIN_ROW_Y, PIN0_X, PITCH = 12.7, -BL / 2 + 4.4, 2.54        # pin 0 is next to the antenna end
MODULE_TOP = 3.1                                             # ESP-WROOM-32 can height above the PCB
BTN_X, BTN_DY = BL / 2 - 4.0, 8.5                            # EN / BOOT buttons near the USB end

# header positions (0 = antenna end) of the pins we use
PLUS_Y  = [(1, 23), (2, 22), (5, 21), (7, 19), (8, 18), (9, 5), (10, 17), (11, 16), (12, 4)]
MINUS_Y = [(6, 32), (7, 33), (8, 25), (9, 26), (10, 27), (11, 14), (14, 13)]

# ---- case ----
WALL, FLOOR, TOP = 2.4, 2.0, 2.0
UNDER = 9.0                     # room under the board for the header pins
ABOVE = 13.0                    # board top -> lid underside (LED bodies + resistors)
IN_X0, IN_X1 = -35.0, BL / 2 + 0.5
IN_HW = 22.5                    # inner half-width
LED_D, LED_PITCH, LED_ROW_Y = 5.15, 6.2, 18.6
R_OUT = 3.0
LIP_H, LIP_T, FIT = 4.0, 1.2, 0.2
USB_W, USB_Z0, USB_Z1 = 13.0, None, None

Z_BOARD = FLOOR + UNDER; Z_BTOP = Z_BOARD + BT
Z_SPLIT = Z_BTOP + 4.0
Z_UNDER_TOP = Z_BTOP + ABOVE; Z_TOP = Z_UNDER_TOP + TOP
USB_Z0, USB_Z1 = Z_BOARD - 1.0, Z_BTOP + 6.0

def rbox(x0, y0, x1, y1, z0, z1, r=0.0):
    w, d = x1 - x0, y1 - y0
    if r <= 0: return M.cube([w, d, z1 - z0]).translate([x0, y0, z0])
    cs = m3d.CrossSection.square([w - 2 * r, d - 2 * r]).translate([r, r]).offset(r, m3d.JoinType.Round)
    return cs.extrude(z1 - z0).translate([x0, y0, z0])

def cyl(x, y, z0, z1, d, seg=48): return M.cylinder(z1 - z0, d / 2, d / 2, seg).translate([x, y, z0])

def led_xs(pins):
    c = np.mean([PIN0_X + i * PITCH for i, _ in pins]); n = len(pins)
    return [c + (k - (n - 1) / 2) * LED_PITCH for k in range(n)]

OX0, OX1, OHW = IN_X0 - WALL, IN_X1 + WALL, IN_HW + WALL
outer = lambda z0, z1: rbox(OX0, -OHW, OX1, OHW, z0, z1, R_OUT)
inner = lambda z0, z1, grow=0.0: rbox(IN_X0 - grow, -IN_HW - grow, IN_X1 + grow, IN_HW + grow, z0, z1, max(R_OUT - WALL + grow, 0.4))

# ================= base =================
base = outer(0, Z_SPLIT) - inner(FLOOR, Z_SPLIT + 1)
base -= inner(Z_SPLIT - LIP_H, Z_SPLIT + 1, grow=LIP_T + FIT) - inner(0, Z_SPLIT - LIP_H)   # rebate for the cover's lip
# end ledges the board sits on + fences that keep it centred
for x0, x1 in ((-BL / 2 - 0.6, -BL / 2 + 3.0), (BL / 2 - 3.0, IN_X1)):
    base += rbox(x0, -BW / 2 + 1.0, x1, BW / 2 - 1.0, FLOOR - 0.01, Z_BOARD)
for sy in (1, -1):
    for x0, x1 in ((-BL / 2 - 0.6, -BL / 2 + 3.0), (BL / 2 - 3.0, IN_X1)):
        y0 = sy * (BW / 2 + 0.3); y1 = sy * (BW / 2 + 2.0)
        base += rbox(x0, min(y0, y1), x1, max(y0, y1), FLOOR - 0.01, Z_BTOP + 0.8)
base += rbox(-BL / 2 - 2.0, -BW / 2 + 1.0, -BL / 2 - 0.3, BW / 2 - 1.0, FLOOR - 0.01, Z_BTOP + 0.8)  # antenna-end stop
# snap grooves (2 per long side) and a pry notch at the antenna end
GZ = Z_SPLIT - LIP_H / 2
for sy in (1, -1):
    for gx in (-18.0, 14.0):
        g = M.cylinder(10.0, 0.55, 0.55, 24).rotate([0, 90, 0]).translate([gx - 5, sy * (IN_HW + LIP_T + FIT), GZ])
        base -= g
base -= rbox(OX0 - 1, -4, OX0 + 1.2, 4, Z_SPLIT - 1.6, Z_SPLIT + 1)
# USB-C opening
base -= rbox(IN_X1 - 1, -USB_W / 2, OX1 + 1, USB_W / 2, USB_Z0, USB_Z1 + 5, 1.0)
# vent slots in the floor
for vx in np.arange(-20, 21, 8):
    base -= rbox(vx - 1.2, -9, vx + 1.2, 9, -1, FLOOR + 1, 1.0)

# ================= cover (built upright, printed upside down) =================
cover = outer(Z_SPLIT, Z_TOP) - inner(Z_SPLIT - 1, Z_UNDER_TOP)
lip = inner(Z_SPLIT - LIP_H, Z_SPLIT + 0.01, grow=LIP_T) - inner(Z_SPLIT - LIP_H - 1, Z_SPLIT + 1)
cover += lip
for sy in (1, -1):                                             # snap bumps on the lip
    for gx in (-18.0, 14.0):
        cover += M.cylinder(8.0, 0.45, 0.45, 24).rotate([0, 90, 0]).translate([gx - 4, sy * (IN_HW + LIP_T), GZ])
holes = []
for sy, pins in ((1, PLUS_Y), (-1, MINUS_Y)):
    for x, (_, gpio) in zip(led_xs(pins), pins):
        cover -= cyl(x, sy * LED_ROW_Y, Z_UNDER_TOP - 1, Z_TOP + 1, LED_D)
        holes.append((round(float(x), 2), round(sy * LED_ROW_Y, 2), gpio))
for sy in (1, -1):                                             # EN / BOOT pen holes
    cover -= cyl(BTN_X, sy * BTN_DY, Z_UNDER_TOP - 1, Z_TOP + 1, 4.0)
cover += rbox(-20, -3, -6, 3, Z_BTOP + MODULE_TOP + 0.2, Z_UNDER_TOP + 0.01, 1.0)   # holds the board down on the module
cover -= rbox(IN_X1 - 1, -USB_W / 2, OX1 + 1, USB_W / 2, USB_Z0, USB_Z1, 1.0)        # USB opening continues into the cover

def save(m, name):
    mm = m.to_mesh(); t = trimesh.Trimesh(mm.vert_properties[:, :3], mm.tri_verts)
    t.export(os.path.join(OUT, name)); return t

tb = save(base, "LightShow16-Case-base.stl")
cover_print = cover.rotate([180, 0, 0])                       # flat top on the bed
mm = cover_print.to_mesh(); tc = trimesh.Trimesh(mm.vert_properties[:, :3], mm.tri_verts)
tc.apply_translation([0, 0, -tc.bounds[0][2]]); tc.export(os.path.join(OUT, "LightShow16-Case-cover-unlabeled.stl"))
save(cover, "_cover-assembled.stl")
json.dump({"holes": holes, "z": {"board": Z_BOARD, "board_top": Z_BTOP, "split": Z_SPLIT, "lid_under": Z_UNDER_TOP, "top": Z_TOP}},
          open(os.path.join(HERE, "layout.json"), "w"), indent=1)
print("base", tb.extents.round(1), tb.is_watertight, "| cover", tc.extents.round(1), tc.is_watertight)
print("outer size", round(OX1 - OX0, 1), "x", round(2 * OHW, 1), "x", round(Z_TOP, 1))
print("check overlap base/cover:", round((base ^ cover).volume(), 2), "mm3")
