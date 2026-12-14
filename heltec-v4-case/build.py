import sys, math, numpy as np, trimesh
EXT = '--ext' in sys.argv          # external SMA antenna version
from manifold3d import Manifold, CrossSection, JoinType
# ---------------- PARAMETERS (mm) ----------------
BL, BW, BT = 52.1, 25.8, 1.0          # Heltec WiFi LoRa 32 V4: 51.7 x 25.4 (Heltec datasheet), PCB ~1 mm (+clearance)
TOPCLR = 6.6                          # room above PCB (OLED, 2.4 GHz spring antenna, buttons)
UNDERCLR = 3.2                        # room under PCB (battery connector) above the battery
BATT_L, BATT_W, BATT_T = 68.0, 37.0, 12.0  # MakerFocus 3000 mAh (spec 67 x 36 x 12, +-2)
PRG_SHIFT = 0.2                      # v3.3: BOOT/PRG peg 0.2 mm toward USB-C from the original spot (v3.2 had 0.6: too far)
RST_GAP, PRG_GAP = 1.4, 1.0          # v3.4: both pegs 0.3 mm shorter again (v3.3 test print: closed case still pressed the buttons)
BTN_X, BTN_DY, BTN_H = 3.0, 8.7, 2.0  # measured from photo: ~2-3 mm from USB edge, ~4 mm from each long edge  # PRG/RST: from USB edge, offset from centre, height
WALL, FLOOR, TOP = 2.8, 1.6, 1.6    # v3.2: thicker walls so the deeper snap grooves stay strong
TONGUE, GAP = 1.0, 0.2
SNAP = 0.75                          # v3.2: taller snap bumps (was 0.55)
SHELF_T, STANDOFF = 1.2, 3.0
ANT_D, ANT_L = 4.9, 48.0              # included coil antenna ~4.2 mm dia, ~48 mm long
# -------------------------------------------------
zb = FLOOR + BATT_T + 0.5 + UNDERCLR  # PCB bottom (board rests on end ledges like v1)
z_sh = zb
z_seam = zb + BT + 1.0
z_ceil = zb + BT + TOPCLR
z_top = z_ceil + TOP
X0, Y0 = -0.8, -1.0
X1 = max(BL + 0.6, X0 + BATT_L + 0.8)
Y1 = max(BW + 9.5, Y0 + BATT_W + 0.8)   # strip on the high-y side holds the antenna
assert X1 - X0 >= BATT_L + 0.8 and Y1 - Y0 >= BATT_W + 0.8

def box(x0,x1,y0,y1,z0,z1): return Manifold.cube((x1-x0,y1-y0,z1-z0)).translate((x0,y0,z0))
def ext(cs,z0,z1): return Manifold.extrude(cs, z1-z0).translate((0,0,z0))
def rect(x0,x1,y0,y1): return CrossSection.square((x1-x0,y1-y0)).translate((x0,y0))
def rnd(cs,r): return cs.offset(-r,JoinType.Round).offset(r,JoinType.Round)
def cyl(x,y,z0,z1,d,n=40): return Manifold.cylinder(z1-z0,d/2,d/2,n).translate((x,y,z0))
def ccw(p):
    a=sum(p[i][0]*p[(i+1)%len(p)][1]-p[(i+1)%len(p)][0]*p[i][1] for i in range(len(p))); return p if a>0 else p[::-1]
def prism_xz(pts,y0,y1): return Manifold.extrude(CrossSection([ccw(pts)]), y1-y0).rotate((90,0,0)).translate((0,y1,0))
def prism_yz(pts,x0,x1): return Manifold.extrude(CrossSection([ccw(pts)]), x1-x0).rotate((90,0,0)).rotate((0,0,90)).translate((x0,0,0))
def vol(m): return m.volume()

inner = rnd(rect(X0,X1,Y0,Y1),0.8); outer = inner.offset(WALL,JoinType.Round)
ycen = (Y0+Y1)/2
usb = box(X0-WALL-1, X0+1.0, BW/2-6.25, BW/2+6.25, zb-0.6, zb+BT+6.0)

# ================= BASE =================
bot = ext(outer,0,z_seam) - ext(inner,FLOOR,z_seam+1)
bot = bot + ext(inner.offset(TONGUE,JoinType.Round),z_seam-0.01,z_seam+3.0) - ext(inner,z_seam-1,z_seam+4)   # lip on the wall
SNAP_X = [X0 + (X1-X0)*f for f in (0.18, 0.5, 0.82)]   # v3.2: 3 bumps per side (was 2)
for xc in SNAP_X:
    bot = bot + prism_yz([(Y0-TONGUE+0.01,z_seam+1.0),(Y0-TONGUE-SNAP,z_seam+1.35),(Y0-TONGUE+0.01,z_seam+2.8)],xc-7,xc+7)
    bot = bot + prism_yz([(Y1+TONGUE-0.01,z_seam+1.0),(Y1+TONGUE-0.01,z_seam+2.8),(Y1+TONGUE+SNAP,z_seam+1.35)],xc-7,xc+7)
# USB-end ledge: cantilevered from the end wall with a 45 deg underside (same as v1, which fit well)
span = 1.2 - X0
bot = bot + prism_xz([(X0, zb), (1.2, zb), (1.2, zb-1.0), (X0, zb-1.0-span)], 0.8, BW-0.8)
# far-end support: a rib bridging wall to wall under the board's far end; the battery slides underneath
RIB0, RIB1 = BL-1.2, BL+1.8
bot = bot + box(RIB0, RIB1, Y0-0.01, Y1+0.01, zb-1.6, zb)
assert zb-1.6 > FLOOR+BATT_T+0.3, "rib would hit the battery"
bot = bot - usb
bot = bot - box(X1+TONGUE+0.2,X1+WALL+1,ycen-5,ycen+5,z_seam-1.0,z_seam+0.01)   # pry scoop
# battery wire slot through ledge region at the far end corner (wire runs up to the board)
# (battery connector on the V3 is underneath; the gap above the battery leaves room for the wire)

# ================= LID =================
lid = ext(outer,z_seam,z_top) - ext(inner,z_seam-1,z_ceil) - ext(inner.offset(TONGUE+GAP,JoinType.Round),z_seam-1,z_seam+3.2)
for xc in SNAP_X:
    lid = lid - box(xc-8,xc+9,Y0-TONGUE-GAP-SNAP-0.1,Y0-TONGUE-GAP+0.01,z_seam+0.9,z_seam+2.9)
    lid = lid - box(xc-8,xc+8,Y1+TONGUE+GAP-0.01,Y1+TONGUE+GAP+SNAP+0.1,z_seam+0.9,z_seam+2.9)
lid = lid - usb
lid = lid - box(X1-0.5,X1+WALL+1,ycen-5,ycen+5,z_seam-0.01,z_seam+1.2)          # pry notch
# OLED window (generous; clear PETG)
wcx, wcy, wx, wy = 31.2, BW/2, 27.5, 16.0     # measured: OLED glass centre ~31 mm from the USB edge
win = Manifold.hull(box(wcx-wx/2,wcx+wx/2,wcy-wy/2,wcy+wy/2,z_ceil-0.1,z_ceil+0.2) +
                    box(wcx-wx/2-1.0,wcx+wx/2+1.0,wcy-wy/2-1.0,wcy+wy/2+1.0,z_top+0.01,z_top+0.02))
lid = lid - win - box(wcx-wx/2,wcx+wx/2,wcy-wy/2,wcy+wy/2,z_ceil-0.5,z_top+1)
# PRG / RST flexure buttons: hinge at the long walls, clear of the window
for by in (BW/2-BTN_DY, BW/2+BTN_DY):
    s_, fx0, fx1 = 0.6, BTN_X-3.0, BTN_X+3.0
    if by < BW/2: f, h = by+3.2, Y0+0.3
    else:         f, h = by-3.2, by+9.0          # high side: stop before the antenna strip clips
    ylo, yhi = min(f,h), max(f,h)
    fe0, fe1 = (f, f+s_) if by < BW/2 else (f-s_, f)
    lid = lid - (box(fx0-s_,fx0,ylo,yhi,z_ceil-1,z_top+1) + box(fx1,fx1+s_,ylo,yhi,z_ceil-1,z_top+1) + box(fx0-s_,fx1+s_,fe0,fe1,z_ceil-1,z_top+1))
    hz0, hz1 = (h, h+3.0) if by < BW/2 else (h-3.0, h)
    lid = lid - box(fx0,fx1,hz0,hz1,z_ceil-0.1,z_ceil+0.6)
    px = BTN_X - (PRG_SHIFT if by > BW/2 else 0.0)   # PRG/BOOT is on the high-y side (antenna-strip side)
    gap = PRG_GAP if by > BW/2 else RST_GAP
    lid = lid + cyl(px,by,zb+BT+BTN_H+gap,z_ceil+0.05,3.2)
    lid = lid - Manifold.sphere(2.6,40).translate((px,by,z_top+2.6-0.5))
assert wcx-wx/2-1.0 > BTN_X+3.0+0.6+1.0, "window too close to buttons"
# board hold-down posts (press on the PCB edge strips, away from parts)
for px in (1.8, wcx-wx/2-2.0, BL-2.2):
    for py in (1.0, BW-1.0):
        if px < 6 and abs(py - (BW/2 + (BTN_DY if py>BW/2 else -BTN_DY))) < 3.5: continue
        lid = lid + cyl(px,py,zb+BT+0.05,z_ceil+0.05,1.8)
# v3.3 antenna holder + board stops, all built on the far-end rib (the battery already slides under it).
# The v3.2 wall clips hung over the battery and snapped off; this is one solid block.
COIL_R = 2.25                                    # coil antenna ~4.2-4.5 mm across
bat_top = FLOOR + BATT_T
acy = Y1 - COIL_R - 0.35                         # coil against the long wall
acz = bat_top + COIL_R                           # coil lies on the battery
rib_lo = zb - 1.6
# (1) stiffer rib: deeper in x where the USB-C push lands (kept clear of the SMA connector on the high side)
bot = bot + box(RIB1-0.01, RIB1+3.4, Y0-0.01, 24.0, rib_lo, zb)
# (2) end stops: the board's far edge butts against these when a USB-C plug is pushed in
STOP_H = BT + 0.9
for y0_, y1_ in ((Y0-0.01, 12.0), (21.0, 26.2)):          # gap in the middle for the antenna lead from the IPEX plug
    bot = bot + box(BL-0.15, RIB1+3.4 if y1_ < 24 else RIB1, y0_, y1_, zb-0.01, zb+STOP_H)
# (3) side peg on the low-y edge so the board cannot shift sideways at the far end
bot = bot + box(RIB0, BL+0.01, Y0-0.01, -0.15, zb-0.01, zb+STOP_H)
# (4) antenna block: solid, from the board's high-y edge to the wall, coil snaps into a channel
blk = box(BL-4.6, RIB1, 26.1, Y1+0.01, rib_lo, rib_lo+4.6)
chan = Manifold.cylinder(30, COIL_R+0.15, COIL_R+0.15, 48).rotate((0,90,0)).translate((BL-10, acy, acz))
mouth = box(BL-10, RIB1+5, acy-1.95, acy+1.95, acz, rib_lo+10)   # 3.9 mm mouth: the coil (4.2-4.5) clicks past it
bot = bot + (blk - chan - mouth)
# cable notch in the lid's antenna-strip so the IPEX lead can pass at the far end
if EXT:
    # SMA bulkhead (IPEX->SMA pigtail) through the far-end wall, U-slot open to the seam so it drops in from above
    sy, szc, r = Y1 - 7.5, FLOOR + BATT_T + 5.0, 3.35   # straight bulkhead SMA, hex clears the battery          # 1/4-36 thread = 6.35 mm -> 6.7 mm hole
    hole = Manifold.cylinder(WALL+4, r, r, 48).rotate((0,90,0)).translate((X1-2, sy, szc)) + box(X1-2, X1+WALL+2, sy-r, sy+r, szc, z_seam+0.01)
    bot = bot - hole
    lid = lid - hole                                  # tiny relief so the lid clears the barrel
    # clear the inner ledge and the shelf rim around the connector body
    # flat spot outside for the nut and washer
    sma_dummy = Manifold.cylinder(15, 4.6, 4.6, 6).rotate((0,90,0)).translate((X1-15, sy, szc))   # hex flange + crimp body, 15 mm inside
    # V4: the board is 1.5 mm longer than the V3, so the far-end rib and antenna block now reach the SMA body; notch them
    keep = Manifold.cylinder(15.5, 4.9, 4.9, 6).rotate((0,90,0)).translate((X1-15.5, sy, szc))
    print("SMA notch removes", round(vol(bot ^ keep),1), "mm3 from the base")
    bot = bot - keep
# ================= dummies & checks =================
board = box(0,BL-0.4,0,BW-0.4,zb,zb+BT)
under_parts_z = zb-STANDOFF+0.3
top_parts = box(1,BL-1,1.5,BW-1.9,zb+BT,zb+BT+TOPCLR-1.0)   # envelope for OLED/components (keeps 1 mm under ceiling)
under_parts = box(3,BL-3,3,BW-3,zb-3.0,zb)
batt = box(X0+0.4,X0+0.4+BATT_L,Y0+0.4,Y0+0.4+BATT_W,FLOOR,FLOOR+BATT_T)
btns = box(BTN_X-1.5,BTN_X+1.5,BW/2-BTN_DY-2,BW/2-BTN_DY+2,zb+BT,zb+BT+BTN_H) + box(BTN_X-PRG_SHIFT-1.5,BTN_X-PRG_SHIFT+1.5,BW/2+BTN_DY-2,BW/2+BTN_DY+2,zb+BT,zb+BT+BTN_H)
ant = Manifold.cylinder(ANT_L-2, COIL_R-0.1, COIL_R-0.1, 32).rotate((0,90,0)).translate((1.5,acy,acz+0.1))
top_parts_free = top_parts - box(0,8,0,BW,0,99)   # button region checked separately
if EXT:
    pass
checks = {"base vs board":bot^board, "base vs battery":bot^batt, "lid vs board":lid^board,
  "lid vs top parts":lid^top_parts_free, "lid vs battery":lid^batt, "base vs under parts":bot^under_parts,
  "lid vs base":lid^bot, "plungers vs buttons":lid^btns, "antenna vs board":ant^board, "antenna vs battery":ant^batt,
  "antenna vs base":ant^bot, "antenna vs lid":ant^lid, "battery vs board":batt^board, "battery vs under parts":batt^under_parts}
if EXT: checks.update({"SMA body vs battery": sma_dummy^batt, "SMA body vs base": sma_dummy^bot, "SMA body vs board": sma_dummy^board, "SMA body vs lid": sma_dummy^lid, "SMA body vs antenna clips": sma_dummy^lid})
for k,v in checks.items(): print(f"{k:24s} {vol(v):8.3f} mm3")
print(f"outer: {X1-X0+2*WALL:.1f} x {Y1-Y0+2*WALL:.1f} x {z_top:.1f} mm")
def tm(m):
    g=m.to_mesh(); return trimesh.Trimesh(np.array(g.vert_properties)[:,:3], np.array(g.tri_verts))
B, L = tm(bot), tm(lid)
Lp = L.copy(); Lp.apply_transform(trimesh.transformations.rotation_matrix(np.pi,[1,0,0])); Lp.apply_translation([0,0,-Lp.bounds[0][2]])
sfx = "-ext" if EXT else ""; B.export(f"stl/Heltec-V4-Case-base{sfx}.stl"); Lp.export(f"stl/Heltec-V4-Case-lid{sfx}.stl"); print("watertight", B.is_watertight, Lp.is_watertight)
import pickle; pickle.dump({"bot":B,"lid":L,"parts":tm(board+top_parts+batt+ant)}, open("/dev/null","wb"))
if "--dbg" in sys.argv:
    for n,m in (("lid^bot",lid^bot),("lid^top",lid^top_parts_free)):
        for p in m.decompose(): print(n, [round(v,2) for v in p.bounding_box()], round(p.volume(),3))
if "--flapchk" in sys.argv:
    # each flap must be attached only along its hinge: slice the lid top and count the flap's connection
    for by in (BW/2-BTN_DY, BW/2+BTN_DY):
        f = by+3.2 if by<BW/2 else by-3.2
        h = Y0+0.3 if by<BW/2 else by+9.0
        flapzone = box(BTN_X-3.6, BTN_X+3.6, min(f,h)+0.01, max(f,h)-3.01, z_ceil-6, z_top)   # flap minus hinge zone
        others = lid - box(BTN_X-3.0, BTN_X+3.0, min(f,h)-1, max(f,h)+1, z_ceil-8, z_top+1)
        print("flap", round(by,1), "touching other lid parts:", round(vol(flapzone ^ others),3))
if "--dbg3" in sys.argv:
    for p in (shelf^bot).decompose(): print("shelf^bot", [round(v,2) for v in p.bounding_box()], round(p.volume(),3))
