import sys, numpy as np, trimesh
from manifold3d import Manifold, CrossSection, JoinType, OpType

# ---------------- PARAMETERS (mm) ----------------
VARIANT = sys.argv[1] if len(sys.argv)>1 else "slim"
UNDER = {"slim": 9.5, "jumper": 23.0}[VARIANT]   # room under ESP32 PCB (pins down / dupont jumpers)
BL, BW, BT = 48.6, 25.6, 1.6      # NodeMCU-32S (ESP-32S V1.1) 48.26 x 25.4 + clearance
COMP = 3.4                        # tallest part on top (WROOM can / USB-C)
BTN_X, BTN_H = 2.8, 2.5             # BOOT/EN: centre from USB edge (verified Tidbit v5 pegs), height
BTN_Y = {'BOOT': 4.93, 'EN': 21.03}  # across the board (BOOT on the SD / low-y side)
PLX = 3.6                           # v3: legs 1.3 mm away from the USB end (v2 2.3 missed the switches)
SCR_DX = 1.5                        # v3: real soldered screen sits 1.5 mm further from the USB end than v2 assumed
OL, OW = 27.3, 27.8               # 0.96" SSD1306 OLED PCB (x along header edge)
OPCB, OGLASS = 1.2, 1.4
WALL, FLOOR, TOP = 2.4, 1.6, 1.6
TONGUE, GAP = 1.0, 0.2
SNAP = 0.55                       # snap bump height (was 0.35)           # lip sits on the inner part of the base wall (fully supported)
# --------------------------------------------------
zb = FLOOR + UNDER                # PCB bottom
z_seam = zb + BT + 1.0
# v2: the screen is SOLDERED onto the ESP32 pins (Tidbit Stacked Screen standard): 6.0 mm above the
# board, its 4 pins on pins 6-9 (from the USB end) of the EN-side row. v1 assumed a centred, clip-held screen.
zt = zb + BT                      # ESP32 PCB top
pin = lambda k: 0.94 + (k-1)*2.54 # pin centres along the board, k from the USB end
ROWA = BW/2 + 11.43               # EN-side pin row (screen header row)
OL = 27.5
OL_X0 = (pin(6)+pin(9))/2 - OL/2 + SCR_DX; OL_X1 = OL_X0 + OL      # 5.2 .. 32.7
OL_Y1 = ROWA + 2.5; OL_Y0 = OL_Y1 - OW                    # -1.07 .. 26.73
ocx, ocy = (OL_X0+OL_X1)/2, (OL_Y0+OL_Y1)/2
yO0 = OL_Y0
z_oled = zt + 6.0                 # OLED PCB back
z_ceil = z_oled + OPCB + OGLASS + 1.0   # 1 mm over the glass (solder height varies a little)
z_top = z_ceil + TOP
SD_DEPTH = 14.0                   # microSD module sticks out ~14 mm past the board's low-y edge (BOOT / GND-P23-P22 row side)
X0, X1, Y0, Y1 = -0.8, BL+2.4, -(SD_DEPTH+1.5), BW+5.2   # interior

def box(x0,x1,y0,y1,z0,z1):
    return Manifold.cube((x1-x0,y1-y0,z1-z0)).translate((x0,y0,z0))
def ext(cs,z0,z1): return Manifold.extrude(cs, z1-z0).translate((0,0,z0))
def rect(x0,x1,y0,y1): return CrossSection.square((x1-x0,y1-y0)).translate((x0,y0))
def rnd(cs,r): return cs.offset(-r,JoinType.Round).offset(r,JoinType.Round)
def cyl(x,y,z0,z1,d,n=40): return Manifold.cylinder(z1-z0,d/2,d/2,n).translate((x,y,z0))
def ccw(pts):
    a=sum(pts[i][0]*pts[(i+1)%len(pts)][1]-pts[(i+1)%len(pts)][0]*pts[i][1] for i in range(len(pts)))
    return pts if a>0 else pts[::-1]
def prism_xz(pts,y0,y1):   # polygon in (x,z), extruded along y
    cs = CrossSection([ccw(pts)]); m = Manifold.extrude(cs, y1-y0)  # (x,y)->(x,z)
    return m.rotate((90,0,0)).translate((0,y1,0))
def prism_yz(pts,x0,x1):   # polygon in (y,z), extruded along x
    cs = CrossSection([ccw([(p[0],p[1]) for p in pts])]); m = Manifold.extrude(cs, x1-x0)
    return m.rotate((90,0,0)).rotate((0,0,90)).translate((x0,0,0))

inner = rnd(rect(X0,X1,Y0,Y1),0.8)  # rounded interior
outer = inner.offset(WALL,JoinType.Round)
usb = box(X0-WALL-1, X0+1.5, BW/2-6.25, BW/2+6.25, zb-0.3, zb+6.7)
ycen = (Y0+Y1)/2

# ================= BOTTOM =================
bot = ext(outer,0,z_seam) - ext(inner,FLOOR,z_seam+1)
tongue = ext(inner.offset(TONGUE,JoinType.Round),z_seam-0.01,z_seam+3.0) - ext(inner,z_seam-1,z_seam+4)
bot = bot + tongue
LOW_BUMPS = (5.5, BL-4.5)          # low-y side: near the ends, away from the SD slot
for xc in LOW_BUMPS:
    bot = bot + prism_yz([(Y0-TONGUE+0.01,z_seam+1.0),(Y0-TONGUE-SNAP,z_seam+1.35),(Y0-TONGUE+0.01,z_seam+2.8)],xc-5,xc+5)
for xc in (BL*0.27, BL*0.76):
    bot = bot + prism_yz([(Y1+TONGUE-0.01,z_seam+1.0),(Y1+TONGUE-0.01,z_seam+2.8),(Y1+TONGUE+SNAP,z_seam+1.35)],xc-7,xc+7)
bot = bot + box(X0,2.0,2.9,BW-2.9,FLOOR-0.1,zb)            # USB-end ledge (between header rows)
bot = bot + box(BL-2.2,BL-0.4,2.9,BW-2.9,FLOOR-0.1,zb)         # antenna-end ledge
bot = bot + box(X0,2.0,BW+0.25,BW+1.8,FLOOR-0.1,zb+1.4)    # side locators
bot = bot + box(X0,2.0,-2.2,-0.2,FLOOR-0.1,zb+1.4) + box(BL-2.2,BL-0.4,-2.2,-0.2,FLOOR-0.1,zb+1.4) + box(X0,-0.15,2.9,BW-2.9,FLOOR-0.1,zb+1.4)
bot = bot + box(BL-2.2,BL-0.4,BW+0.25,BW+1.8,FLOOR-0.1,zb+1.4)
for y0,y1 in ((2.9,6.3),(BW-6.3,BW-2.9)):                  # USB-end hold-down lips
    bot = bot + box(X0-0.1,0.6,y0,y1,zb+BT+0.15,z_seam)
# antenna-end snap clip (cantilever from floor)
cy0,cy1 = BW/2-4, BW/2+4
bot = bot + box(BL+0.2,BL+1.6,cy0,cy1,FLOOR-0.1,zb+BT+2.2)
bot = bot + prism_xz([(BL+0.25,zb+BT+0.9),(BL+0.25,zb+BT+2.2),(BL-0.65,zb+BT+0.9)],cy0,cy1)
bot = bot - usb
# pry notch (bottom half): shallow scoop in top edge
bot = bot - box(X1+TONGUE+0.2,X1+WALL+1,ycen-5,ycen+5,z_seam-1.0,z_seam+0.01)

# ================= LID =================
lid = ext(outer,z_seam,z_top) - ext(inner,z_seam-1,z_ceil) - ext(inner.offset(TONGUE+GAP,JoinType.Round),z_seam-1,z_seam+3.2)   # rabbet for the lip
for xc in LOW_BUMPS:
    lid = lid - box(xc-6,xc+6,Y0-TONGUE-GAP-SNAP-0.1,Y0-TONGUE-GAP+0.01,z_seam+0.9,z_seam+2.9)
for xc in (BL*0.27, BL*0.76):
    lid = lid - box(xc-8,xc+8,Y1+TONGUE+GAP-0.01,Y1+TONGUE+GAP+SNAP+0.1,z_seam+0.9,z_seam+2.9)
lid = lid - usb
lid = lid - box(X1-0.5,X1+WALL+1,ycen-5,ycen+5,z_seam-0.01,z_seam+1.2)   # pry notch
# display window over the stacked screen's glass (same opening as the verified Stacked Screen lid),
# with a 0.5 mm chamfer on top
wx0, wx1, wy0, wy1 = 4.5+SCR_DX, (pin(6)+pin(9))/2 + 12.6 + SCR_DX, ROWA - 18.0, ROWA - 3.0
lid = lid - box(wx0,wx1,wy0,wy1,z_ceil-0.5,z_top+1) - box(wx0-0.5,wx1+0.5,wy0-0.5,wy1+0.5,z_top-0.5,z_top+1)
# flexure buttons: U-slot tongues in the lid top + legs down to BOOT / EN, beside the screen's USB-end edge
s_, fx0, fx1 = 0.6, X0+0.6, PLX+0.8
for nm, by in BTN_Y.items():
    if by < BW/2: f, h = by+3.2, -1.3            # free end, hinge
    else:         f, h = by-3.2, Y1-0.3
    ylo, yhi = min(f,h), max(f,h)
    fe0, fe1 = (f, f+s_) if by < BW/2 else (f-s_, f)
    slot = (box(fx0-s_,fx0,ylo,yhi,z_ceil-1,z_top+1) + box(fx1,fx1+s_,ylo,yhi,z_ceil-1,z_top+1)
            + box(fx0-s_,fx1+s_,fe0,fe1,z_ceil-1,z_top+1))
    lid = lid - slot
    hz0, hz1 = (h, h+3.0) if by < BW/2 else (h-3.0, h)
    # v7: the thinned hinge now ramps in at 45 degrees instead of a sharp step, and the slot ends at the hinge are
    # rounded, so the bend is spread out instead of cracking at one corner (v6's BOOT flap snapped off there)
    lid = lid - Manifold.hull(box(fx0,fx1,hz0,hz1,z_ceil-0.1,z_ceil+0.6) + box(fx0,fx1,hz0-0.7,hz1+0.7,z_ceil-0.1,z_ceil-0.09))
    for xs in (fx0-s_/2, fx1+s_/2):
        lid = lid - cyl(xs, h, z_ceil-1, z_top+1, 1.0, 24)
    gap_ = 0.2                                # v7: BOOT now 0.2 mm clear of its switch like EN (v3-v6 BOOT sat right on it, so snapping the lid on pushed down on the switch)
    tip = zt+BTN_H+gap_
    lx = PLX - (0.2 if nm == 'BOOT' else 0.0)   # v5b: BOOT leg 0.3 mm back toward the screen (v4 moved it 0.5 toward USB; EN is right)
    lid = lid + cyl(lx,by,tip,zt+7.6,2.0)                                    # slim leg past the screen edge
    lid = lid + Manifold.cylinder(z_ceil+0.05-(zt+7.6),1.0,1.6,40).translate((lx,by,zt+7.6))   # flares to 3.2 mm under the flap
    lid = lid - Manifold.sphere(2.0,40).translate((lx,by,z_top+2.0-0.4))   # finger dimple
# pads over the screen's 4 corners (outside the glass) stop it lifting; 0.8 mm clear of the board
for x0 in (OL_X0+0.8, OL_X1-3.2):
    for (y0,y1) in ((OL_Y0+0.3, OL_Y0+2.4), (OL_Y1-3.1, OL_Y1-0.3)):
        lid = lid + box(x0, x0+2.4, y0, y1, z_oled+OPCB+0.8, z_ceil+0.05)
# SHELF lettering (v4: was only in the v1 STL, never in this script, so v2 lost it). Reads with USB end on the left.
from matplotlib.textpath import TextPath
from matplotlib.font_manager import FontProperties
def text_xs(txt, h):
    tp = TextPath((0,0), txt, size=1, prop=FontProperties(family="DejaVu Sans", weight="bold"))
    polys = [np.array(p) for p in tp.to_polygons() if len(p) > 2]
    cs = CrossSection()
    for p in polys: cs = cs + CrossSection([ccw([tuple(q) for q in p])])   # S H E L F have no holes: plain union
    b = cs.bounds(); sc = h / (b[3]-b[1]); return cs.scale((sc, sc)), sc
TXT_H = 8.5                                             # v5: bigger (was 7.0); ~38 mm wide
TXT_SIDE = 'sd'                                          # v5: which band: 'sd' (SD-cap edge) or 'en' (EN-side edge)
tcs, _ = text_xs("SHELF", TXT_H); tcs = tcs.rotate(180); b = tcs.bounds()   # v5: flipped 180 (v4 read upside down)
tcx = (X0 + X1)/2 + 1.5                                  # v5: centred side to side (nudged clear of the button flaps)
tcy = (Y0 - WALL + wy0)/2 - 0.8 if TXT_SIDE == 'sd' else (wy1 + Y1 + WALL)/2 + 0.3
tcs = tcs.translate((tcx-(b[0]+b[2])/2, tcy-(b[1]+b[3])/2))
lid = lid - Manifold.extrude(tcs, 1.0).translate((0,0,z_top-0.6))
# the lid is ~2 mm taller than v1: stiffening bands inside the top of both long walls keep the snap firm
lid = lid + box(X0+1.0, X1-1.0, Y0-0.01, Y0+1.2, z_ceil-2.0, z_ceil+0.05)
lid = lid + box(fx1+s_+0.6, X1-1.0, Y1-1.2, Y1+0.01, z_ceil-2.0, z_ceil+0.05)


# ================= SD CARD SLOT + POP-ON CAP =================
# v6: v1-v5 had a ring-shaped collar that began 4.6 mm (base) / 4.3 mm (lid) above the print bed and stuck out
# sideways over nothing, so its whole underside was printed in mid-air: that was the "stringy" ledge.
# Now the ledge is a full-height block: it starts ON the bed in both halves (base: z=0, lid: z=z_top), no overhang.
# The cap no longer wraps under/over it; it is a front plate with two side arms that click onto the block's ends.
SLOT_W, SLOT_Z0, SLOT_Z1 = 15.0, zb-3.5, zb+5.5        # tall slot: works whether the card sits a bit high or low
COL, COL_OUT = 3.0, 6.0                                 # side wall of the block, how far it stands off the case
sdx = BL/2                                              # module + card are centred on the board
wall_out = Y0 - WALL
yE = wall_out - COL_OUT                                 # outer end of the block
cx_r, cx_l = sdx+SLOT_W/2+COL, sdx-SLOT_W/2-COL
slot = box(sdx-SLOT_W/2, sdx+SLOT_W/2, yE-1, Y0+0.5, SLOT_Z0, SLOT_Z1)
collar = box(cx_l, cx_r, yE, wall_out+0.01, 0, z_top)
# click bumps on the two ends: upright ridges (print cleanly), on base AND lid halves, 45 degree tapered top and bottom
CAPSNAP = 0.9                                           # v7: was 0.65, cap was too loose
bz0, bz1 = 5.0, z_top-5.0
def endbump(x, sgn, g=0.0):                             # g = how much bigger (for the matching groove in the cap)
    def prof(h, z):
        yb, yc, yt = wall_out-3.2-g, wall_out-1.7, wall_out-0.8+g
        return [(x-sgn*0.3, yb, z), (x+sgn*h, yc-g/2, z), (x+sgn*h, yc+g/2, z), (x-sgn*0.3, yt, z)]
    h = CAPSNAP+g
    pts = prof(0.0, bz0-g) + prof(h, bz0-g+h) + prof(h, bz1+g-h) + prof(0.0, bz1+g)
    return Manifold.hull_points(np.array(pts))
collar = collar + endbump(cx_r, 1) + endbump(cx_l, -1)
# finger scoops, now cut straight through top and bottom (no shelf above the bed), so you can pinch the card out
SC_W, SC_D = 5.0, 3.0
collar = collar - box(sdx-SC_W, sdx+SC_W, yE-1, yE+SC_D, -1, z_top+1)
lower = box(-50, 150, -80, 80, -1, z_seam)
bot = bot + (collar ^ lower) - slot - box(sdx-SLOT_W/2, sdx+SLOT_W/2, yE-1, Y0+0.5, SLOT_Z0, z_seam+3.2)   # also clear the lip inside the slot
lid = lid + (collar - lower) - slot

# cap: front plate + two springy arms. Prints front plate down; everything rises straight off the bed.
CLR, CW = 0.15, 1.26                                    # v7: side clearance 0.15 (was 0.25), arm thickness (3 lines)
PLATE, POCKET = 1.6, 2.5                                # front plate, room past the block for the card's end
FIT = 0.3                                               # gap between the cap's inner block and the case block
cz0, cz1 = 0.3, z_top-0.3                               # just inside the case height, so the case still sits flat
iy1 = wall_out - 0.2                                    # arms stop just short of the case wall
iyB = yE - FIT                                          # face of the cap's inner block
iyP = iyB - POCKET                                      # inner face of the front plate
iyF = iyP - PLATE                                       # outside face (on the bed)
ix0, ix1 = cx_l-CLR, cx_r+CLR
cap = box(ix0-CW-1.4, ix1+CW+1.4, iyF, iyP, cz0, cz1)    # plate, 1.4 mm wider each side = pull lips
for xa in (ix0-CW, ix1): cap = cap + box(xa, xa+CW, iyP-0.01, iy1, cz0, cz1)
REL = 0.9                                               # relief beside the arms, so they flex over their full length
core = box(ix0+REL, ix1-REL, iyP-0.01, iyB, cz0, cz1) - box(sdx-SLOT_W/2, sdx+SLOT_W/2, iyP, iyB+1, SLOT_Z0, SLOT_Z1)
cap = cap + core
for z0p, z1p in ((cz0, SLOT_Z0), (SLOT_Z1, cz1)):        # plugs that fill the finger scoops, so no dust gets to the card
    cap = cap + box(sdx-SC_W+FIT, sdx+SC_W-FIT, iyB-0.01, yE+SC_D-FIT, z0p, z1p)
for z0p, z1p in ((SLOT_Z0-0.5, SLOT_Z0+1.4), (SLOT_Z1-1.4, SLOT_Z1+0.5)):   # keys: hook inside the slot so the cap can't slide up or down
    cap = cap + box(sdx-SC_W+FIT, sdx+SC_W-FIT, iyP-0.01, yE+SC_D-FIT, z0p, z1p)
for z0p, z1p in ((SLOT_Z0+FIT, SLOT_Z0+1.4), (SLOT_Z1-1.4, SLOT_Z1-FIT)):
    cap = cap + box(sdx-SLOT_W/2+FIT, sdx+SLOT_W/2-FIT, iyP-0.01, yE+SC_D-FIT, z0p, z1p)
cap = cap - endbump(cx_r, 1, 0.1) - endbump(cx_l, -1, 0.1)                  # grooves: closed ends keep the cap from sliding up/down
for x, sgn in ((ix0, 1), (ix1, -1)):                    # 0.5 mm lead-in at the mouth
    cs = CrossSection([ccw([(x-sgn*0.5, iy1+0.01), (x+sgn*0.01, iy1+0.01), (x+sgn*0.01, iy1-0.8)])])
    cap = cap - Manifold.extrude(cs, z_top+2).translate((0,0,-1))
    for zr in (2.2, z_top-3.0):                         # crush ribs: 0.1 mm squeeze takes up the side play
        cap = cap + box(min(x, x+sgn*(CLR+0.2)), max(x, x+sgn*(CLR+0.2)), iyB+0.5, iy1-1.2, zr, zr+0.8)

# ================= dummy parts for fit check =================
esp = box(0,BL,0,BW,zb,zb+BT) + box(-1,7.3,BW/2-4.5,BW/2+4.5,zb+BT,zb+BT+3.2) \
      + box(BL-25.5,BL,BW/2-9,BW/2+9,zb+BT,zb+BT+0.8) + box(BL-25.5,BL-7,BW/2-9,BW/2+9,zb+BT,zb+BT+COMP) \
      + box((BL-48.26)/2,(BL+48.26)/2,0.13,2.67,zb-2.5,zb) + box((BL-48.26)/2,(BL+48.26)/2,BW-2.67,BW-0.13,zb-2.5,zb)
pins_down = 8.5 if VARIANT=="slim" else 2.5+14
esp_pins = box((BL-48.26)/2,(BL+48.26)/2,0.6,2.2,zb-pins_down,zb+BT+1.5) + box((BL-48.26)/2,(BL+48.26)/2,BW-2.2,BW-0.6,zb-pins_down,zb+BT+1.5)
btns = sum([box(BTN_X-2,BTN_X+2,by-1.5,by+1.5,zt,zt+BTN_H) for by in BTN_Y.values()], Manifold())
oled = box(OL_X0,OL_X1,OL_Y0,OL_Y1,z_oled,z_oled+OPCB) + \
       box(OL_X0+0.4,OL_X1-0.4,OL_Y0+2.6,OL_Y1-5.6,z_oled+OPCB,z_oled+OPCB+OGLASS)
hdr_len = 2.5 + (8.6 if VARIANT=="slim" else 14)   # slim: 4-pin female socket on the OLED pins
oled_hdr = box(pin(6)-1.27,pin(9)+1.27,ROWA-1.27,ROWA+1.27,zt+1.5,z_oled)   # screen pins soldered into the ESP32 pins

def vol(m): return m.volume() if hasattr(m,'volume') else m.get_volume()
sdmod = box(sdx-8.8, sdx+8.8, -SD_DEPTH, 0.0, zb-1.0, zb+BT+2.0)                  # module PCB + socket (approx.)
card = box(sdx-5.6, sdx+5.6, -SD_DEPTH-8.5, -SD_DEPTH+2.0, zb+0.4, zb+1.6)        # card sticking out ~8.5 mm
capped = cap
checks = {"bottom vs board":bot^esp, "bottom vs board pins":bot^esp_pins, "lid vs board":lid^esp,
          "lid vs OLED":lid^oled, "bottom vs OLED header/jumpers":bot^oled_hdr, "lid vs OLED header":lid^oled_hdr,
          "board vs OLED":esp^oled, "board vs OLED header":esp^oled_hdr, "lid vs bottom":lid^bot,
          "plungers touching buttons":lid^btns, "SD module vs base":sdmod^bot, "SD module vs lid":sdmod^lid,
          "card vs base":card^bot, "card vs lid":card^lid, "card vs cap":card^cap, "cap vs base (crush ribs only)":cap^bot, "cap vs lid (crush ribs only)":cap^lid}
for k,v in checks.items():
    print(f"{k:32s} overlap {vol(v):.3f} mm3", flush=True)
print(f"outer size: {X1-X0+2*WALL:.1f} x {Y1-Y0+2*WALL:.1f} x {z_top:.1f} mm")

def tm(m):
    g = m.to_mesh(); return trimesh.Trimesh(np.array(g.vert_properties)[:,:3], np.array(g.tri_verts))
B, L = tm(bot), tm(lid)
C = tm(cap)
for ang in (np.pi/2, -np.pi/2):               # pick the orientation with the closed end flat on the bed
    T = C.copy(); T.apply_transform(trimesh.transformations.rotation_matrix(ang,[1,0,0])); T.apply_translation(-T.bounds[0])
    zz = T.vertices[T.faces][:,:,2]
    if T.area_faces[np.all(np.abs(zz)<1e-4,axis=1)].sum() > 300: break
T.export('stl/Shelf-Case-SD-cap.stl')
# print orientation: lid flipped (top on bed)
Lp = L.copy(); Lp.apply_transform(trimesh.transformations.rotation_matrix(np.pi,[1,0,0])); Lp.apply_translation([0,0,-Lp.bounds[0][2]])
B.export("stl/Shelf-Case-base.stl"); Lp.export("stl/Shelf-Case-lid.stl")
# assembled copies (as it sits on the desk, cap on) for the page's 3D view and preview picture
import os; os.makedirs("stl/assembled", exist_ok=True)
# v6 guard: nothing at the SD ledge may print in mid-air again (flat undersides off the bed, in print orientation)
def midair(m, y0, y1):
    c, n = m.triangles_center, m.face_normals
    return m.area_faces[(n[:,2] < -0.75) & (c[:,2] > 0.3) & (c[:,1] > y0) & (c[:,1] < y1)].sum()
g1, g2 = midair(B, -99, wall_out-0.05), midair(Lp, -wall_out+0.05, 99)
print(f"mid-air area at the SD ledge: base {g1:.2f}, lid {g2:.2f} mm2"); assert g1 < 0.5 and g2 < 0.5
B.export("stl/assembled/base.stl"); L.export("stl/assembled/lid.stl"); C.export("stl/assembled/sd-cap.stl")
tm(box(wx0, wx1, wy0, wy1, z_ceil-0.6, z_ceil-0.5)).export("stl/assembled/screen.stl")
print("watertight", B.is_watertight, Lp.is_watertight)
import pickle; pickle.dump({"cap":tm(cap),"sd":tm(sdmod+card),"bot":B,"lid":L,"esp":tm(esp+btns),"oled":tm(oled),"z_seam":z_seam}, open("/dev/null","wb"))
if "--dbg" in sys.argv:
    for p in (bot^esp).decompose(): print(p.bounding_box(), round(p.volume(),3))
if "--lipchk" in sys.argv:
    # every point of the lip must have base wall directly beneath it
    under = (ext(inner.offset(TONGUE,JoinType.Round),z_seam-0.5,z_seam-0.01) - ext(inner,z_seam-1,z_seam)) - bot - usb
    print("unsupported area under lip (mm3 in 0.5mm slab):", round(vol(under),3))
if "--dbg2" in sys.argv:
    for p in (bot^esp_pins).decompose(): print(p.bounding_box(), round(p.volume(),3))
    for p in (lid^esp_pins).decompose(): print("lid", p.bounding_box(), round(p.volume(),3))
