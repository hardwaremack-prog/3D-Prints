import sys, numpy as np, trimesh
from manifold3d import Manifold, CrossSection, JoinType, OpType

# ---------------- PARAMETERS (mm) ----------------
VARIANT = sys.argv[1] if len(sys.argv)>1 else "slim"
UNDER = {"slim": 9.5, "jumper": 23.0}[VARIANT]   # room under ESP32 PCB (pins down / dupont jumpers)
BL, BW, BT = 48.6, 25.6, 1.6      # NodeMCU-32S (ESP-32S V1.1) 48.26 x 25.4 + clearance
COMP = 3.4                        # tallest part on top (WROOM can / USB-C)
BTN_X, BTN_DY, BTN_H = 4.0, 8.0, 2.5   # BOOT/EN: dist from USB edge, offset from centre, height
OL, OW = 27.3, 27.8               # 0.96" SSD1306 OLED PCB (x along header edge)
OPCB, OGLASS = 1.2, 1.4
WALL, FLOOR, TOP = 2.4, 1.6, 1.6
TONGUE, GAP = 1.0, 0.2
SNAP = 0.55                       # snap bump height (was 0.35)           # lip sits on the inner part of the base wall (fully supported)
# --------------------------------------------------
zb = FLOOR + UNDER                # PCB bottom
z_seam = zb + BT + 1.0
z_oled = zb + BT + COMP + 1.6     # OLED PCB back
z_ceil = z_oled + OPCB + OGLASS + 0.1
z_top = z_ceil + TOP
yO0 = BW + 2.5 + 1.3 - OW         # OLED low-y edge (header row hangs outside board edge)
ocx, ocy = BL/2, yO0 + OW/2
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
sy = yO0+OW-1.3
for sx in (ocx-5.4-1.6, ocx+5.4):
    bot = bot + box(sx, sx+1.6, sy-1.2, sy+1.2, FLOOR-0.1, zb-1.0)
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
# display window (chamfered outward)
wx, wy, wcy = 25.5, 14.5, ocy - 0.2
win = Manifold.hull(box(ocx-wx/2,ocx+wx/2,wcy-wy/2,wcy+wy/2,z_ceil-0.1,z_ceil+0.2) +
                    box(ocx-wx/2-1.2,ocx+wx/2+1.2,wcy-wy/2-1.2,wcy+wy/2+1.2,z_top+0.01,z_top+0.02))
lid = lid - win - box(ocx-wx/2,ocx+wx/2,wcy-wy/2,wcy+wy/2,z_ceil-0.5,z_top+1)
# flexure buttons: U-slot tongues in the lid top + plungers to BOOT / EN
for by in (BW/2-BTN_DY, BW/2+BTN_DY):
    # flap runs from the button out to the nearest long wall (hinge at the wall), clear of the window
    s_, fx0, fx1 = 0.6, BTN_X-3.0, BTN_X+3.0
    if by < BW/2: f, h = by+3.2, -1.3            # free end, hinge
    else:         f, h = by-3.2, Y1-0.3
    ylo, yhi = min(f,h), max(f,h)
    fe0, fe1 = (f, f+s_) if by < BW/2 else (f-s_, f)
    slot = (box(fx0-s_,fx0,ylo,yhi,z_ceil-1,z_top+1) + box(fx1,fx1+s_,ylo,yhi,z_ceil-1,z_top+1)
            + box(fx0-s_,fx1+s_,fe0,fe1,z_ceil-1,z_top+1))
    lid = lid - slot
    hz0, hz1 = (h, h+3.0) if by < BW/2 else (h-3.0, h)
    lid = lid - box(fx0,fx1,hz0,hz1,z_ceil-0.1,z_ceil+0.6)                   # thinned hinge (1.0 mm)
    gap_ = 0.1 if by < BW/2 else 0.4          # BOOT (IO0, low-y side) peg 0.3 mm longer: less travel
    lid = lid + cyl(BTN_X,by,zb+BT+BTN_H+gap_,z_ceil+0.05,3.2)                  # plunger
    lid = lid - Manifold.sphere(2.6,40).translate((BTN_X,by,z_top+2.6-0.5))   # finger dimple
# OLED clip fingers on the two x-ends + locator posts on the y-ends
for sgn in (-1,1):
    xin = ocx + sgn*(OL/2+0.2)
    xf0, xf1 = (xin-1.0, xin) if sgn<0 else (xin, xin+1.0)
    lid = lid + box(xf0,xf1,ocy-4,ocy+4,z_oled-0.8,z_ceil+0.05)
    lip = [(xin,z_oled-0.05),(xin,z_oled-0.8),(xin-sgn*0.5,z_oled-0.05)]
    lid = lid + prism_xz(lip,ocy-4,ocy+4)
for px in (ocx-9, ocx+9):
    lid = lid + box(px-1.5,px+1.5,yO0-1.0,yO0-0.2,z_oled+0.3,z_ceil+0.05)
    lid = lid + box(px-1.5,px+1.5,yO0+OW+0.2,yO0+OW+1.0,z_oled+0.6,z_ceil+0.05)


# ================= SD CARD SLOT + POP-ON CAP =================
SLOT_W, SLOT_Z0, SLOT_Z1 = 15.0, zb-3.5, zb+5.5        # tall slot: works whether the card sits a bit high or low
COL, COL_OUT = 3.0, 3.0                                 # collar frame width, how far it stands off the wall
sdx = BL/2                                              # module + card are centred on the board
wall_out = Y0 - WALL
slot = box(sdx-SLOT_W/2, sdx+SLOT_W/2, wall_out-COL_OUT-1, Y0+0.5, SLOT_Z0, SLOT_Z1)
collar = box(sdx-SLOT_W/2-COL, sdx+SLOT_W/2+COL, wall_out-COL_OUT, wall_out+0.01, SLOT_Z0-COL, SLOT_Z1+COL)
# snap bumps on the collar's two ends (base half), steep face toward the wall so the cap clicks on and stays
cx_r, cx_l = sdx+SLOT_W/2+COL, sdx-SLOT_W/2-COL
CAPSNAP = 0.4
bz0, bz1 = SLOT_Z0-COL+0.8, min(z_seam-0.4, SLOT_Z0-COL+6.8)
def endbump(x, sgn):
    pts = [(x-sgn*0.01, wall_out-COL_OUT+0.3), (x+sgn*CAPSNAP, wall_out-1.2), (x-sgn*0.01, wall_out-0.9)]
    cs = CrossSection([ccw(pts)]); return Manifold.extrude(cs, bz1-bz0).translate((0,0,bz0))
collar = collar + endbump(cx_r, 1) + endbump(cx_l, -1)
lower = box(-50, 150, -80, 80, -1, z_seam)
bot = bot + (collar ^ lower) - slot - box(sdx-SLOT_W/2, sdx+SLOT_W/2, wall_out-COL_OUT-1, Y0+0.5, SLOT_Z0, z_seam+3.2)   # also clear the lip inside the slot
lid = lid + (collar - lower) - slot
assert SLOT_Z1+COL < z_top and SLOT_Z0-COL > 0

# cap: a cup that slides over the collar and covers the card end
CLR, CW = 0.2, 1.2
CARD_OUT = 5.5                                          # room for the card sticking out past the collar
ix0, ix1 = cx_l-CLR, cx_r+CLR
iz0, iz1 = SLOT_Z0-COL-CLR, SLOT_Z1+COL+CLR
iy1 = wall_out - 0.2                                    # cap rim stops just short of the case wall
iy0 = wall_out - COL_OUT - CARD_OUT
cap = box(ix0-CW, ix1+CW, iy0-CW, iy1, iz0-CW, iz1+CW) - box(ix0, ix1, iy0, iy1+1, iz0, iz1)
for x, sgn in ((ix1, 1), (ix0, -1)):                    # grooves for the collar bumps
    cap = cap - box(min(x, x+sgn*(CAPSNAP+0.15)), max(x, x+sgn*(CAPSNAP+0.15)), wall_out-2.9, wall_out-0.3, bz0-0.3, bz1+0.3)
cap = cap + box(sdx-5, sdx+5, iy0-CW, iy0-CW+2.2, iz1+CW-0.01, iz1+CW+1.4)   # pull ridge on top, flush with the end (prints on the bed)

# ================= dummy parts for fit check =================
esp = box(0,BL,0,BW,zb,zb+BT) + box(-1,7.3,BW/2-4.5,BW/2+4.5,zb+BT,zb+BT+3.2) \
      + box(BL-25.5,BL,BW/2-9,BW/2+9,zb+BT,zb+BT+0.8) + box(BL-25.5,BL-7,BW/2-9,BW/2+9,zb+BT,zb+BT+COMP) \
      + box((BL-48.26)/2,(BL+48.26)/2,0.13,2.67,zb-2.5,zb) + box((BL-48.26)/2,(BL+48.26)/2,BW-2.67,BW-0.13,zb-2.5,zb)
pins_down = 8.5 if VARIANT=="slim" else 2.5+14
esp_pins = box((BL-48.26)/2,(BL+48.26)/2,0.6,2.2,zb-pins_down,zb+BT+1.5) + box((BL-48.26)/2,(BL+48.26)/2,BW-2.2,BW-0.6,zb-pins_down,zb+BT+1.5)
btns = sum([box(BTN_X-2,BTN_X+2,by-1.5,by+1.5,zb+BT,zb+BT+BTN_H) for by in (BW/2-BTN_DY,BW/2+BTN_DY)], Manifold())
oled = box(ocx-OL/2,ocx+OL/2,yO0,yO0+OW,z_oled,z_oled+OPCB) + \
       box(ocx-26.7/2,ocx+26.7/2,yO0+OW-5-19.26,yO0+OW-5,z_oled+OPCB,z_oled+OPCB+OGLASS)
hdr_len = 2.5 + (8.6 if VARIANT=="slim" else 14)   # slim: 4-pin female socket on the OLED pins
oled_hdr = box(ocx-5.2,ocx+5.2,yO0+OW-1.3-1.3,yO0+OW-1.3+1.3,z_oled-hdr_len,z_oled)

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
print("watertight", B.is_watertight, Lp.is_watertight)
import pickle; pickle.dump({"cap":tm(cap),"sd":tm(sdmod+card),"bot":B,"lid":L,"esp":tm(esp+btns),"oled":tm(oled),"z_seam":z_seam}, open("/dev/null","wb"))
if "--dbg" in sys.argv:
    for p in (bot^esp).decompose(): print(p.bounding_box(), round(p.volume(),3))
if "--lipchk" in sys.argv:
    # every point of the lip must have base wall directly beneath it
    under = (ext(inner.offset(TONGUE,JoinType.Round),z_seam-0.5,z_seam-0.01) - ext(inner,z_seam-1,z_seam)) - bot - usb
    print("unsupported area under lip (mm3 in 0.5mm slab):", round(vol(under),3))
if "--flapchk" in sys.argv:
    for by in (BW/2-BTN_DY, BW/2+BTN_DY):
        f = by+3.2 if by<BW/2 else by-3.2
        print("flap", round(by,2), "free end", round(f,2), "window chamfer x-min", round(ocx-wx/2-1.2,2), "finger x", round(ocx-OL/2-1.2,2))
if "--dbg2" in sys.argv:
    for p in (bot^esp_pins).decompose(): print(p.bounding_box(), round(p.volume(),3))
    for p in (lid^esp_pins).decompose(): print("lid", p.bounding_box(), round(p.volume(),3))
