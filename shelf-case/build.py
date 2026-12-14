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
    lid = lid - box(fx0,fx1,hz0,hz1,z_ceil-0.1,z_ceil+0.6)                   # thinned hinge (1.0 mm)
    gap_ = 0.0 if nm == 'BOOT' else 0.2       # v3: legs 0.1/0.2 mm longer so they reach the switches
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
SLOT_W, SLOT_Z0, SLOT_Z1 = 15.0, zb-3.5, zb+5.5        # tall slot: works whether the card sits a bit high or low
COL, COL_OUT = 3.0, 6.0                                 # collar frame width, how far it stands off the wall (v5: 6.0, was 3.0 - longer ledge for the cap to grip)
sdx = BL/2                                              # module + card are centred on the board
wall_out = Y0 - WALL
slot = box(sdx-SLOT_W/2, sdx+SLOT_W/2, wall_out-COL_OUT-1, Y0+0.5, SLOT_Z0, SLOT_Z1)
collar = box(sdx-SLOT_W/2-COL, sdx+SLOT_W/2+COL, wall_out-COL_OUT, wall_out+0.01, SLOT_Z0-COL, SLOT_Z1+COL)
# snap bumps on the collar's two ends (base half), steep face toward the wall so the cap clicks on and stays
cx_r, cx_l = sdx+SLOT_W/2+COL, sdx-SLOT_W/2-COL
CAPSNAP = 0.8                                           # v4: 0.8 (v2-v3 0.65) so the click still bites 0.55 mm with the 0.25 clearance
bz0, bz1 = SLOT_Z0-COL+0.8, SLOT_Z1+COL-0.8          # v4: bumps run the full collar height (base AND lid halves), was base only
def endbump(x, sgn):
    pts = [(x-sgn*0.01, wall_out-3.0), (x+sgn*CAPSNAP, wall_out-1.2), (x-sgn*0.01, wall_out-0.9)]   # v5: fixed 2.1 mm bump near the wall
    cs = CrossSection([ccw(pts)]); return Manifold.extrude(cs, bz1-bz0).translate((0,0,bz0))
collar = collar + endbump(cx_r, 1) + endbump(cx_l, -1)
# v5: finger scoops top and bottom of the collar's outer end, so you can still pinch the card out
for zc in (SLOT_Z0-COL/2, SLOT_Z1+COL/2):
    collar = collar - box(sdx-5.0, sdx+5.0, wall_out-COL_OUT-1, wall_out-COL_OUT+3.0, zc-COL, zc+COL)
lower = box(-50, 150, -80, 80, -1, z_seam)
bot = bot + (collar ^ lower) - slot - box(sdx-SLOT_W/2, sdx+SLOT_W/2, wall_out-COL_OUT-1, Y0+0.5, SLOT_Z0, z_seam+3.2)   # also clear the lip inside the slot
lid = lid + (collar - lower) - slot
assert SLOT_Z1+COL < z_top and SLOT_Z0-COL > 0

# cap: a cup that slides over the collar and covers the card end
CLR, CW = 0.25, 1.4                                     # v4: sliding clearance 0.25 (leftover fuzz can't jam it); the crush ribs below set the fit
CARD_OUT = 2.5                                          # room past the collar end (v5: the longer collar already covers most of the card)
ix0, ix1 = cx_l-CLR, cx_r+CLR
iz0, iz1 = SLOT_Z0-COL-CLR, SLOT_Z1+COL+CLR
iy1 = wall_out - 0.2                                    # cap rim stops just short of the case wall
iy0 = wall_out - COL_OUT - CARD_OUT
cap = box(ix0-CW, ix1+CW, iy0-CW, iy1, iz0-CW, iz1+CW) - box(ix0, ix1, iy0, iy1+1, iz0, iz1)
for x, sgn in ((ix1, 1), (ix0, -1)):                    # grooves for the collar bumps
    cap = cap - box(min(x, x+sgn*(CAPSNAP+0.15)), max(x, x+sgn*(CAPSNAP+0.15)), wall_out-3.3, wall_out-0.3, bz0-0.3, bz1+0.3)
cap = cap - Manifold.hull(box(ix0-0.5,ix1+0.5,iy1-0.01,iy1+0.5,iz0-0.5,iz1+0.5) + box(ix0,ix1,iy1-0.8,iy1-0.79,iz0,iz1))   # v3: 0.5 mm lead-in
# v4 crush ribs: 3 on the inside top + 3 on the inside bottom, 0.15 mm interference. They squash a little on the
# first push, so the fit comes out snug every time even when the print is a bit over or under size.
RIB = CLR + 0.15
for rx in (sdx-7.0, sdx, sdx+7.0):
    for z0r, z1r in ((iz0, iz0+RIB), (iz1-RIB, iz1)):
        cap = cap + box(rx-0.4, rx+0.4, iy0, iy1-1.3, z0r, z1r)
cap = cap + box(sdx-5, sdx+5, iy0-CW, iy0-CW+2.2, iz1+CW-0.01, iz1+CW+1.4)   # pull ridge on top, flush with the end (prints on the bed)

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
          "card vs base":card^bot, "card vs lid":card^lid, "card vs cap":card^cap, "cap vs base":cap^bot, "cap vs lid":cap^lid}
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
