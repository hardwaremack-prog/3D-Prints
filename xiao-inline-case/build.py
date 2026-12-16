"""TidyOS Pro XIAO inline case: XIAO ESP32S3 + Wio-SX1262 with the 4-pin OLED soldered straight onto D2-D5
(TidyOS Pro 3.6.24's "Inline" setting), and a small microSD module inside.
Run from this folder: python3 build.py   (needs manifold3d, trimesh, matplotlib)
Frame = looking at the front: x right (USB end at the left), y up (the screen's pin edge is up), z toward you.
0,0 is the middle of the XIAO. The XIAO's underside faces the front, so D0-D6 run left to right along the top."""
import numpy as np, trimesh, itertools
from manifold3d import Manifold, CrossSection, JoinType

# ---------------- PARAMETERS (mm) ----------------
STACK = 12.7                   # XIAO + LoRa board, without header plastic or pins (measured "a little less than 1/2 inch")
PLASTIC, LIFT = 2.5, 2.0       # header plastic on the XIAO, then the printed spacer: keeps the screen's back off the cut pins
SPACER = PLASTIC+LIFT
BL, BW = 21.0, 17.8
OL, OW, OPCB, OGLASS = 27.5, 27.8, 1.2, 1.4
PIN_EDGE = 2.5                 # screen's pin row to its edge (verified: Shelf Case / Tidbit Stacked Screen)
XPLAY = 1.0                    # a soldered screen can sit up to this much left or right of centre on its pins
SDW, SDL, SDT = 17.6, 18.0, 1.6      # microSD module (as in the Shelf Case)
CARD_OUT = 8.5                 # card sticks out of the module this far
WALL, FLOOR, TOP = 2.4, 1.6, 1.6
TONGUE, GAP, SNAP = 1.0, 0.2, 0.55
BTN = 8.1                      # LoRa board's button, from the USB edge
# --------------------------------------------------
ROW = 7.62
OCX = 1.27                     # middle of D2-D5
OX0, OX1 = OCX-OL/2, OCX+OL/2
OY1 = ROW+PIN_EDGE; OY0 = OY1-OW
X0 = OX0-XPLAY-0.2; Y0, Y1 = -19.0, OY1+0.4
SDX0 = 15.4; SDX1 = SDX0+SDL; SDY = Y1-0.4-SDW/2
X1 = SDX1+5.0
z_oled = FLOOR+0.6+STACK+SPACER
z_ceil = z_oled+OPCB+OGLASS+0.1; z_top = z_ceil+TOP
z_seam = 12.4
zx = z_oled-SPACER-1.2                        # the XIAO's USB side
z_usb = zx-1.6                                # (USB shell is 3.2 tall)
z_sd = FLOOR+2.5                              # underside of the SD module
SMA_Y = -13.4

def box(x0,x1,y0,y1,z0,z1): return Manifold.cube((x1-x0,y1-y0,z1-z0)).translate((x0,y0,z0))
def ext(cs,z0,z1): return Manifold.extrude(cs, z1-z0).translate((0,0,z0))
def rect(x0,x1,y0,y1): return CrossSection.square((x1-x0,y1-y0)).translate((x0,y0))
def cyl(x,y,z0,z1,d,d2=None,n=48): return Manifold.cylinder(z1-z0,d/2,(d2 or d)/2,n).translate((x,y,z0))
def ccw(p):
    a=sum(p[i][0]*p[(i+1)%len(p)][1]-p[(i+1)%len(p)][0]*p[i][1] for i in range(len(p))); return p if a>0 else p[::-1]
def prism_yz(pts,x0,x1):
    return Manifold.extrude(CrossSection([ccw(pts)]), x1-x0).rotate((90,0,0)).rotate((0,0,90)).translate((x0,0,0))

inner = rect(X0,X1,Y0,Y1).offset(-0.8,JoinType.Round).offset(0.8,JoinType.Round)
outer = inner.offset(WALL,JoinType.Round)
usb = box(X0-WALL-1, X0+1.0, -6.4, 6.4, z_usb-3.8, z_usb+3.8)      # lets the plug's body in, the port sits a little inside
ymid = (Y0+Y1)/2

# ================= BASE (the back) =================
bot = ext(outer,0,z_seam) - ext(inner,FLOOR,z_seam+1)
bot = bot + (ext(inner.offset(TONGUE,JoinType.Round),z_seam-0.01,z_seam+3.0) - ext(inner,z_seam-1,z_seam+4))
BUMPS = (X0+(X1-X0)*0.25, X0+(X1-X0)*0.75)
for xc in BUMPS:
    bot = bot + prism_yz([(Y0-TONGUE+0.01,z_seam+1.0),(Y0-TONGUE-SNAP,z_seam+1.35),(Y0-TONGUE+0.01,z_seam+2.8)],xc-6,xc+6)
    bot = bot + prism_yz([(Y1+TONGUE-0.01,z_seam+1.0),(Y1+TONGUE-0.01,z_seam+2.8),(Y1+TONGUE+SNAP,z_seam+1.35)],xc-6,xc+6)
f = FLOOR-0.1; zp = z_oled-0.15
def post(x0,x1,y0,y1,foot):                     # holds a corner of the screen up against the lid
    return box(x0,x1,y0,y1,f,zp) + box(*foot,f,z_seam)
bot = bot + post(X0+0.3,-BL/2-0.5, 6.9,Y1-0.3, (X0-0.01,-BL/2-0.5,6.9,Y1+0.01))        # in the corner, clear of the XIAO
bot = bot + post(11.7,15.0, 6.9,Y1-0.3, (11.7,15.0,6.9,Y1+0.01))
for x0,x1,xa,xb in ((X0+0.3,-9.2,X0-0.01,-9.2),(11.7,15.0,11.7,15.0)):
    bot = bot + post(x0,x1,OY0+0.4,OY0+3.9,(xa,xb,OY0+0.4,OY0+4.9))                  # 1.7 mm off the wall: the antenna strip slides behind
# end stop behind the XIAO: takes the push when you plug USB in (the aerial leads pass either side)
bot = bot + box(BL/2+0.3,BL/2+2.3,-3.0,3.0,f,z_oled-2.0) + Manifold.hull(box(BL/2+0.3,BL/2+2.3,-3.0,3.0,9,9.1)+box(BL/2+0.3,BL/2+4.3,-3.0,3.0,f,f+0.1))
# microSD module: two shelves, side rail, end stops
for y0,y1 in ((SDY-SDW/2,SDY-SDW/2+2.0),(SDY+SDW/2-2.0,Y1+0.01)): bot = bot + box(SDX0+0.5,SDX1,y0,y1,f,z_sd)
bot = bot + box(SDX0,SDX1,SDY-SDW/2-1.8,SDY-SDW/2-0.3,f,z_sd+SDT+1.5)
bot = bot + box(SDX0-1.7,SDX0-0.2,SDY-SDW/2-1.8,SDY-SDW/2+1.6,f,z_sd+SDT+1.5)
for y0,y1 in ((SDY-SDW/2-1.8,SDY-6.9),(SDY+6.9,Y1+0.01)): bot = bot + box(SDX1+0.3,X1+0.01,y0,y1,f,z_sd+SDT+2.5)
bot = bot - box(SDX1+0.2,X1+WALL+1,SDY-6.5,SDY+6.5,z_sd-0.9,z_sd+5.6)                  # card slot, tall enough for a fingernail
bot = bot - Manifold.cylinder(WALL+1-0.4,3.25,3.25,48).rotate((0,90,0)).translate((X1-1,SMA_Y,7.0))   # SMA knock-out (thin skin outside)
bot = bot - usb
bot = bot - cyl(-BL/2+BTN,0,-1,FLOOR+1,4.5) - cyl(-BL/2+BTN,0,-0.01,0.8,6.1,4.5)      # over the LoRa board's button
for x in (2.5,6.0,9.5):
    for y0 in (-7.5,2.5): bot = bot - box(x-0.7,x+0.7,y0,y0+5.0,-1,FLOOR+0.01)
bot = bot - box(X1+TONGUE+0.2,X1+WALL+1,ymid-5,ymid+5,z_seam-1.0,z_seam+0.01)         # pry notch

# ================= LID (the front) =================
lid = ext(outer,z_seam,z_top) - ext(inner,z_seam-1,z_ceil) - ext(inner.offset(TONGUE+GAP,JoinType.Round),z_seam-1,z_seam+3.2)
for xc in BUMPS:
    lid = lid - box(xc-7,xc+7,Y0-TONGUE-GAP-SNAP-0.1,Y0-TONGUE-GAP+0.01,z_seam+0.9,z_seam+2.9)
    lid = lid - box(xc-7,xc+7,Y1+TONGUE+GAP-0.01,Y1+TONGUE+GAP+SNAP+0.1,z_seam+0.9,z_seam+2.9)
lid = lid - usb - box(X1-0.5,X1+WALL+1,ymid-5,ymid+5,z_seam-0.01,z_seam+1.2)
wx0,wx1,wy0,wy1 = OCX-12.8, OCX+12.8, OY1-20.5, OY1-5.5                                # the verified window, from the pin edge
lid = lid - box(wx0,wx1,wy0,wy1,z_ceil-0.5,z_top+1) - box(wx0-0.5,wx1+0.5,wy0-0.5,wy1+0.5,z_top-0.5,z_top+1)
lid = lid - box(OCX-5.6,OCX+5.6,ROW-1.4,ROW+1.4,z_ceil-0.01,z_ceil+0.6)               # room for the four soldered pin ends
fz = z_oled+0.3
for x0,x1 in ((OX0+2,OX0+9),(OX1-9,OX1-2)): lid = lid + box(x0,x1,OY0-1.35,OY0-0.35,fz,z_ceil+0.05)
for y0,y1 in ((OY0+1,OY0+8),(OY1-8,OY1-1)): lid = lid + box(OX1+XPLAY,OX1+XPLAY+1.0,y0,y1,fz,z_ceil+0.05)
for x0 in (OX0+1.0,OX1-3.4):                                                            # pads beside the glass, over the posts
    for y0,y1 in ((OY0+0.3,OY0+2.3),(OY1-3.0,OY1-0.3)): lid = lid + box(x0,x0+2.4,y0,y1,z_oled+OPCB+0.1,z_ceil+0.05)
from matplotlib.textpath import TextPath
from matplotlib.font_manager import FontProperties
def text(t,w,cx,cy):
    tp = TextPath((0,0),t,size=10,prop=FontProperties(family="DejaVu Sans",weight="bold"))
    ps = sorted((ccw([tuple(q) for q in p[:-1]]) for p in tp.to_polygons() if len(p)>3), key=lambda p:-abs(CrossSection([p]).area()))
    cs = CrossSection()
    for p in ps:
        q = CrossSection([p]); cs = cs - q if (cs ^ q).area() > 0.5*q.area() else cs + q
    b = cs.bounds(); s = w/(b[2]-b[0]); cs = cs.scale((s,s)); b = cs.bounds()
    return cs.translate((cx-(b[0]+b[2])/2, cy-(b[1]+b[3])/2))
tx = (wx1+0.5+X1+WALL)/2-0.3
lid = lid - Manifold.extrude(text("TidyOS",20.5,tx,-1.5)+text("Pro",10.5,tx,-9.0),1.0).translate((0,0,z_top-0.6))

# ================= stand-ins for the clash checks =================
def stack(h):                                   # seen from the front: screen side up. h = XIAO + LoRa board height
    zt = z_oled-SPACER
    s = box(-BL/2,BL/2,-BW/2,BW/2,zt-1.2,zt) + box(-BL/2-1.5,-BL/2+6,-4.5,4.5,zt-4.4,zt-1.2) + box(-BL/2,BL/2,-BW/2,BW/2,zt-h,zt-5.2)
    return s + box(-8.9,8.9,ROW-1.27,ROW+1.27,zt,zt+PLASTIC) + box(-8.9,8.9,-ROW-1.27,-ROW+1.27,zt,zt+PLASTIC+0.3)
def oled(dx):
    return box(OX0+dx,OX1+dx,OY0,OY1,z_oled,z_oled+OPCB) + box(OX0+0.4+dx,OX1-0.4+dx,OY0+2.6,OY1-5.6,z_oled+OPCB,z_oled+OPCB+OGLASS)
def oparts(dx): return box(OX0+4+dx,OX1-4+dx,OY0,OY1,z_oled-1.6,z_oled) + box(OX0+dx,OX1+dx,OY0+4,OY1-4,z_oled-1.6,z_oled)
pins = box(OCX-4.4,OCX+4.4,ROW-0.5,ROW+0.5,z_oled,z_oled+OPCB+1.9)            # trimmed to 1.9 mm above the screen's board
sd = box(SDX0,SDX1,SDY-SDW/2,SDY+SDW/2,z_sd,z_sd+SDT) + box(SDX1-15,SDX1,SDY-7,SDY+6.5,z_sd+SDT,z_sd+SDT+2)
card = box(SDX1-2,SDX1+CARD_OUT,SDY-5.5,SDY+5.5,z_sd+SDT+0.3,z_sd+SDT+1.3)
spacer = box(-8.9,8.9,ROW-1.5,ROW+1.5,z_oled-LIFT,z_oled) - box(OCX-4.4,OCX+4.4,ROW-0.5,ROW+0.5,z_oled-LIFT-1,z_oled+1)
strip = box(-10,30,Y0,Y0+1.0,FLOOR+0.3,FLOOR+7.3)
P = dict(base=bot, lid=lid, spacer=spacer, boards=stack(STACK), oled_l=oled(-XPLAY), oled_m=oled(0), oled_r=oled(XPLAY), parts_l=oparts(-0.6), parts_m=oparts(0), parts_r=oparts(0.6),
         pins=pins, sd=sd, card=card, lora_antenna=strip)
G = {'oled_l','oled_m','oled_r','parts_l','parts_m','parts_r','pins'}
if __name__ == "__main__":
    ok = True
    for a,b_ in itertools.combinations(P,2):
        if {a,b_} <= G or {a,b_}=={'sd','card'} or (a=='spacer' and b_.startswith('parts')): continue   # (no parts in the pin row)
        v = (P[a]^P[b_]).volume()
        if v > 1e-3: ok = False; print('CLASH',a,b_,round(v,3),[round(q,1) for q in (P[a]^P[b_]).bounding_box()])
    print('no clashes' if ok else 'FIX', f'| outside {X1-X0+2*WALL:.1f} x {Y1-Y0+2*WALL:.1f} x {z_top:.1f} mm | USB centre z {z_usb:.2f} | card past the wall {SDX1+CARD_OUT-X1-WALL:.1f}')
    def tm(m):
        g=m.to_mesh(); return trimesh.Trimesh(np.array(g.vert_properties)[:,:3],np.array(g.tri_verts))
    B,T = tm(bot),tm(lid)
    print('watertight',B.is_watertight,T.is_watertight,'pieces',len(bot.decompose()),len(lid.decompose()))
    B.export('stl/assembled/base.stl'); T.export('stl/assembled/lid.stl')
    tm(box(wx0,wx1,wy0,wy1,z_ceil-0.6,z_ceil-0.5)).export('stl/assembled/screen.stl')
    import os
    if os.path.isdir('/root/tc'):
        for n in ('spacer','boards','oled_m','sd','card','lora_antenna'): tm(P[n]).export(f'/root/tc/i_{n}.stl')
    b0=B.copy(); b0.apply_translation(-b0.bounds[0]); b0.export('stl/XIAO-Inline-Case-base.stl')
    k=tm(spacer); k.apply_translation(-k.bounds[0]); k.export('stl/XIAO-Inline-Case-spacer.stl')
    t=T.copy(); t.apply_transform(trimesh.transformations.rotation_matrix(np.pi,[1,0,0])); t.apply_translation(-t.bounds[0]); t.export('stl/XIAO-Inline-Case-lid.stl')
