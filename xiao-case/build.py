"""TidyOS Pro XIAO case: Seeed XIAO ESP32S3 + Wio-SX1262 on the left, 0.96" 4-pin OLED on the right.
Run from this folder: python3 build.py   (needs manifold3d, trimesh, matplotlib)
Frame: x along the case (USB end = 0), y across (screen's pin edge = high y), z up (table = 0)."""
import numpy as np, trimesh, itertools
from manifold3d import Manifold, CrossSection, JoinType

# ---------------- PARAMETERS (mm) ----------------
STACK = 12.7                      # tallest the two stacked boards can be (Charles measured "a little less than 1/2 inch")
BL, BW = 21.0, 17.8               # XIAO / Wio board size (Seeed)
REST = 1.0                        # ribs the bare XIAO sits on (with header plastic it sits on that, 2.5 up, instead)
FOAM = 0.8                        # gap over the tallest stack, for a bit of foam tape
OL, OW, OPCB, OGLASS = 27.5, 27.8, 1.2, 1.4   # OLED, from the verified Tidbit / Shelf Case
WALL, FLOOR, TOP = 2.4, 1.6, 1.6
TONGUE, GAP, SNAP = 1.0, 0.2, 0.55            # the Shelf Case v5 snap (verified)
BTN = 8.1                         # Wio user button: from the USB edge, on the centre line (Seeed's drawing)
# --------------------------------------------------
L, W = 52.6, 31.2                 # inside
YC = W/2
BX0 = 0.2; BX1 = BX0 + BL + 0.2
z_ceil = FLOOR + REST + STACK + FOAM; z_top = z_ceil + TOP
z_seam = 10.2
OX0 = 24.5; OX1 = OX0 + OL; OY0 = YC - OW/2; OY1 = OY0 + OW
z_oled = z_ceil - OGLASS - 0.1 - OPCB         # back of the screen's board

def box(x0,x1,y0,y1,z0,z1): return Manifold.cube((x1-x0,y1-y0,z1-z0)).translate((x0,y0,z0))
def ext(cs,z0,z1): return Manifold.extrude(cs, z1-z0).translate((0,0,z0))
def rect(x0,x1,y0,y1): return CrossSection.square((x1-x0,y1-y0)).translate((x0,y0))
def cyl(x,y,z0,z1,d,d2=None,n=48): return Manifold.cylinder(z1-z0,d/2,(d2 or d)/2,n).translate((x,y,z0))
def ccw(p):
    a=sum(p[i][0]*p[(i+1)%len(p)][1]-p[(i+1)%len(p)][0]*p[i][1] for i in range(len(p))); return p if a>0 else p[::-1]
def prism_yz(pts,x0,x1):
    return Manifold.extrude(CrossSection([ccw(pts)]), x1-x0).rotate((90,0,0)).rotate((0,0,90)).translate((x0,0,0))

inner = rect(0,L,0,W).offset(-0.8,JoinType.Round).offset(0.8,JoinType.Round)
outer = inner.offset(WALL,JoinType.Round)
# USB-C opening: fits the port whether the XIAO is bare (sits on the ribs) or has header plastic under it
usb = box(-WALL-1, 0.01, YC-5.1, YC+5.1, FLOOR+1.9, FLOOR+7.3)
# recess so a cable's fat plug body can come right up to the port
usb = usb + box(-WALL-1, -1.2, YC-6.6, YC+6.6, FLOOR+0.6, z_seam)

# ================= BASE =================
bot = ext(outer,0,z_seam) - ext(inner,FLOOR,z_seam+1)
bot = bot + (ext(inner.offset(TONGUE,JoinType.Round),z_seam-0.01,z_seam+3.0) - ext(inner,z_seam-1,z_seam+4))
BUMPS = (L*0.25, L*0.75)
for xc in BUMPS:
    bot = bot + prism_yz([(-TONGUE+0.01,z_seam+1.0),(-TONGUE-SNAP,z_seam+1.35),(-TONGUE+0.01,z_seam+2.8)],xc-6,xc+6)
    bot = bot + prism_yz([(W+TONGUE-0.01,z_seam+1.0),(W+TONGUE-0.01,z_seam+2.8),(W+TONGUE+SNAP,z_seam+1.35)],xc-6,xc+6)
f = FLOOR-0.1
bot = bot + box(1.2,2.8,YC-5.0,YC+5.0,f,FLOOR+REST) + box(BX1-2.8,BX1-1.2,YC-5.0,YC+5.0,f,FLOOR+REST)  # ribs
for s in (-1,1):                                           # corner fences: clear of every solder pad
    y0,y1 = sorted((YC+s*(BW/2+0.2), YC+s*(BW/2+1.8)))
    bot = bot + box(-0.01,1.7,y0,y1,f,FLOOR+4.6) + box(BX1-1.5,BX1+1.6,y0,y1,f,FLOOR+4.6)
bot = bot + box(BX1,BX1+1.6,YC-5.0,YC+5.0,f,FLOOR+4.6)      # end stop: takes the push when you plug USB in
for x0 in (OX0+0.2, OX1-3.4):                              # 4 posts hold the screen's corners up against the lid
    for y0 in (OY0+0.2, OY1-3.4):
        bot = bot + box(x0,x0+3.2,y0,y0+3.2,f,z_oled-0.15)
        bot = bot + Manifold.hull(box(x0-0.8 if x0>40 else x0, x0+3.2+(0.8 if x0<40 else 0), y0-0.0, y0+3.2, f, FLOOR+0.2) + box(x0,x0+3.2,y0,y0+3.2,FLOOR+1.0,FLOOR+1.2))
bot = bot - usb
# SMA knock-out (screw-on antenna): 6.5 mm, left closed by a thin skin on the outside
sma_z = 6.9
kn = Manifold.cylinder(WALL+1-0.4,3.25,3.25,48).rotate((0,90,0)).translate((L-1,YC,sma_z))
bot = bot - kn
bot = bot - box(L+TONGUE+0.2,L+WALL+1,YC-5,YC+5,z_seam-1.0,z_seam+0.01)     # pry notch

# ================= LID =================
lid = ext(outer,z_seam,z_top) - ext(inner,z_seam-1,z_ceil) - ext(inner.offset(TONGUE+GAP,JoinType.Round),z_seam-1,z_seam+3.2)
for xc in BUMPS:
    lid = lid - box(xc-7,xc+7,-TONGUE-GAP-SNAP-0.1,-TONGUE-GAP+0.01,z_seam+0.9,z_seam+2.9)
    lid = lid - box(xc-7,xc+7,W+TONGUE+GAP-0.01,W+TONGUE+GAP+SNAP+0.1,z_seam+0.9,z_seam+2.9)
lid = lid - usb - box(L-0.5,L+WALL+1,YC-5,YC+5,z_seam-0.01,z_seam+1.2)
# window: the verified Shelf Case opening, measured from the screen's pin edge
wx0,wx1,wy0,wy1 = OX0+0.8, OX1-1.15, OY1-20.5, OY1-5.5
lid = lid - box(wx0,wx1,wy0,wy1,z_ceil-0.5,z_top+1) - box(wx0-0.5,wx1+0.5,wy0-0.5,wy1+0.5,z_top-0.5,z_top+1)
# fence the screen drops into (gaps at the pin edge for the wires), and pads beside the glass at its corners
c = 0.25; fz = z_oled+0.2
for x0,x1 in ((OX0-c-1.0,OX0-c),(OX1+c,OX1+c+0.36)):
    for y0,y1 in ((OY0+1,OY0+8),(OY1-8,OY1-1)): lid = lid + box(x0,x1,y0,y1,fz,z_ceil+0.05)
for x0,x1 in ((OX0+1,OX0+7),(OX1-7,OX1-1)):
    lid = lid + box(x0,x1,OY0-c-1.0,OY0-c,fz,z_ceil+0.05) + box(x0,x1,OY1+c,OY1+c+1.0,fz,z_ceil+0.05)
for x0 in (OX0+0.6,OX1-3.2):
    for y0,y1 in ((OY0+0.3,OY0+2.3),(OY1-3.0,OY1-0.3)): lid = lid + box(x0,x0+2.6,y0,y1,z_oled+OPCB+0.1,z_ceil+0.05)
# hole over the Wio's button (press with a pen), funnelled from the top; and cooling slots
lid = lid - cyl(BX0+BTN,YC,z_ceil-1,z_top+1,4.5) - cyl(BX0+BTN,YC,z_top-0.8,z_top+0.01,4.5,6.1)
for x in (3.5,7.0,10.5,14.0,17.5):
    for y0 in (3.2,W-8.2): lid = lid - box(x-0.7,x+0.7,y0,y0+5.0,z_ceil-1,z_top+1)
# lettering, engraved 0.6 mm
from matplotlib.textpath import TextPath
from matplotlib.font_manager import FontProperties
tp = TextPath((0,0),"TidyOS Pro",size=10,prop=FontProperties(family="DejaVu Sans",weight="bold"))
polys = sorted((ccw([tuple(q) for q in p[:-1]]) for p in tp.to_polygons() if len(p)>3), key=lambda p:-abs(CrossSection([p]).area()))
tcs = CrossSection()
for p in polys:                                   # biggest first: a later shape inside an earlier one is a hole
    q = CrossSection([p]); tcs = tcs - q if (tcs ^ q).area() > 0.5*q.area() else tcs + q
b = tcs.bounds(); sc = 25.0/(b[2]-b[0]); tcs = tcs.scale((sc,sc)); b = tcs.bounds()
tcs = tcs.translate(((OX0+OX1)/2-(b[0]+b[2])/2, (wy0-0.5)/2-0.2-(b[1]+b[3])/2))
lid = lid - Manifold.extrude(tcs,1.0).translate((0,0,z_top-0.6))

# ================= stand-ins for the clash checks =================
def stack(pz, h):                 # XIAO (bottom) + Wio (top); pz = underside of the XIAO, h = total height above the floor
    x0 = BX0+0.1; x1 = x0+BL; y0,y1 = YC-BW/2, YC+BW/2
    s = box(x0,x1,y0,y1,pz,pz+1.2) + box(x0-1.6,x0+6,YC-4.5,YC+4.5,pz+1.2,pz+4.4) + box(x0,x1,y0,y1,pz+5.0,h)
    if pz > FLOOR+2: s = s + box(x0+1.6,x1-1.6,y0,y0+2.5,FLOOR,pz) + box(x0+1.6,x1-1.6,y1-2.5,y1,FLOOR,pz)
    return s
oled = box(OX0,OX1,OY0,OY1,z_oled,z_oled+OPCB) + box(OX0+0.4,OX1-0.4,OY0+2.6,OY1-5.6,z_oled+OPCB,z_oled+OPCB+OGLASS)
oparts = box(OX0+4,OX1-4,OY0,OY1,z_oled-1.6,z_oled) + box(OX0,OX1,OY0+4,OY1-4,z_oled-1.6,z_oled)
pins = box((OX0+OX1)/2-5.2,(OX0+OX1)/2+5.2,OY1-2.8,OY1-0.2,z_oled-11.2,z_oled)
strip = box(6,46,0,1.0,FLOOR+0.3,FLOOR+7.3)     # the kit's LoRa antenna, 40 x 7 x 1, on the long wall
P = dict(base=bot, lid=lid, bare=stack(FLOOR+REST, FLOOR+REST+STACK), headers=stack(FLOOR+2.5, FLOOR+REST+STACK),
         oled=oled, oled_parts=oparts, oled_pins=pins, lora_antenna=strip)
if __name__ == "__main__":
    ok = True
    for a,b_ in itertools.combinations(P,2):
        if {a,b_} <= {'bare','headers'} or {a,b_} <= {'oled','oled_parts','oled_pins'}: continue
        v = (P[a]^P[b_]).volume()
        if v > 1e-3: ok = False; print('CLASH',a,b_,round(v,3),(P[a]^P[b_]).bounding_box())
    print('no clashes' if ok else 'FIX', f'| outside {L+2*WALL:.1f} x {W+2*WALL:.1f} x {z_top:.1f} mm | z_oled {z_oled:.2f}')
    def tm(m):
        g=m.to_mesh(); return trimesh.Trimesh(np.array(g.vert_properties)[:,:3],np.array(g.tri_verts))
    B,T = tm(bot),tm(lid)
    print('watertight',B.is_watertight,T.is_watertight,'pieces',len(bot.decompose()),len(lid.decompose()))
    B.export('stl/assembled/base.stl'); T.export('stl/assembled/lid.stl')
    tm(box(wx0,wx1,wy0,wy1,z_ceil-0.6,z_ceil-0.5)).export('stl/assembled/screen.stl')
    for n in ('bare','oled','lora_antenna'): tm(P[n]).export(f'/root/tc/{n}.stl')
    b0=B.copy(); b0.apply_translation(-b0.bounds[0]); b0.export('stl/XIAO-Case-base.stl')
    t=T.copy(); t.apply_transform(trimesh.transformations.rotation_matrix(np.pi,[1,0,0])); t.apply_translation(-t.bounds[0]); t.export('stl/XIAO-Case-lid.stl')
