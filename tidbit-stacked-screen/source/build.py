import numpy as np, trimesh, manifold3d as mf
S='../../tidbit-snap-case/stl/'  # run from this folder
def tm2mf(t):
    return mf.Manifold(mf.Mesh(vert_properties=np.asarray(t.vertices,np.float32), tri_verts=np.asarray(t.faces,np.uint32)))
def mf2tm(m):
    g=m.to_mesh(); return trimesh.Trimesh(g.vert_properties[:,:3], g.tri_verts, process=True)
def box(x0,x1,y0,y1,z0,z1):
    return mf.Manifold.cube([x1-x0,y1-y0,z1-z0]).translate([x0,y0,z0])
def cyl(x,y,z0,z1,d,n=40):
    return mf.Manifold.cylinder(z1-z0, d/2, d/2, n).translate([x,y,z0])
U=lambda parts: mf.Manifold.batch_boolean(parts, mf.OpType.Add)

# ---------------- reference geometry (base frame, mm) ----------------
ZB   = 12.7          # top of ESP32 PCB inside the verified base
BX0,BX1 = 4.4, 52.0  # PCB ends (USB end, antenna end)
YC   = 16.07         # board centre line (= USB opening centre)
ROWA, ROWB = YC+11.43, YC-11.43
pin  = lambda k: BX0+0.94+(k-1)*2.54       # k counted from USB end
H    = 6.0           # OLED PCB underside above ESP32 PCB top  <-- the standard
HDR_C = (pin(6)+pin(9))/2                  # centre of the screen's 4 pins
OL_X0, OL_X1 = HDR_C-13.75, HDR_C+13.75    # OLED PCB along the board (27.5, header centred)
OL_Y1 = ROWA+2.5; OL_Y0 = OL_Y1-27.8       # OLED PCB across the board (27.8)
T_OL = 1.2                                 # OLED PCB thickness (datasheet)
GL = (OL_X0+0.4, OL_X1-0.4, OL_Y0+2.6, OL_Y1-5.6)   # glass panel footprint on the PCB
BTN = {'BOOT':(7.2,8.2),'EN':(7.2,24.3)}   # plunger centres (from verified v5 pegs)

# ---------------- the jig v3 (z relative to ESP32 PCB top) ----------------
# v3: sits in a fitted pocket around the ESP32 module can, stops against the back of the
# USB-C port, and holds the screen with end walls + corner hooks (hook in at the USB end,
# click down at the module end). Screen still rests on 4 corner pads; its back stays clear.
zb  = 2.20           # jig underside = bed side when printing (0.3 mm over a ~1.9 mm button)
zs  = 3.15           # pocket ceiling over the ESP32 module can (what the jig sits on)
zu  = 3.30           # pocket ceiling over the USB-C shell
zp  = 2.75           # pocket ceiling over pin solder joints and the chip area
zf  = H - 1.8        # floor under the screen: 1.8 mm room for the parts on its back
LEV = 1.0            # lever thickness (v3.1: was 0.8)
CAN = (28.0, 46.3, YC-8.7, YC+8.6)          # module shield can, measured from your photo
JX0, JX1, JY0, JY1 = 6.4, CAN[1]+1.4, 2.65, OL_Y1+0.95
ZH  = H + T_OL + 0.1                        # underside of the screen hooks
def prism_xz(pts, y0, y1):                  # polygon in (x,z), extruded along y
    return mf.Manifold.extrude(mf.CrossSection([pts]), y1-y0).rotate([90,0,0]).translate([0,y1,0])
J = [box(JX0, JX1, JY0, JY1, zb, zf),
     box(OL_X1+1.9, JX1, JY0, JY1, zf-0.01, 5.2)]          # stiff handle over the module (0.9 gap lets the hook fingers flex)
# 4 corner pads the screen sits on (corners are clear of parts on the screen's back)
cy = [(JY0, OL_Y0+2.4), (OL_Y1-3.2, OL_Y1-0.2)]
for (y0,y1) in cy:
    for (x0,x1) in ((OL_X0+0.2, OL_X0+3.2), (OL_X1-3.2, OL_X1-0.2)):
        J.append(box(x0,x1,y0,y1, zf-0.01, H))
# screen end walls with corner hooks
# v3.2 jig clips: the old ones had a flat shelf printed in mid-air, on posts only ~2 x 0.9 mm.
# Now every lip has a 45 degree underside (prints with no support) and the posts are wider.
# The lips stay outside the glass; only the plain posts run alongside it.
def clip(xw, sgn, reach, y0, y1, t, ly0, ly1, yroot=0.0):
    """xw = wall face next to the screen, sgn = direction the lip points, t = wall thickness"""
    top = ZH + reach + 0.95
    post = box(min(xw, xw-sgn*t), max(xw, xw-sgn*t), y0, y1, zf-0.01, top)
    pts = [(xw-sgn*0.02, ZH-0.02), (xw+sgn*reach, ZH+reach), (xw+sgn*reach, ZH+reach+0.35), (xw-sgn*0.02, top)]
    if sgn < 0: pts = pts[::-1]
    return post + prism_xz(pts, ly0, ly1)
LF = (JY0, OL_Y0+2.4); LN = (26.6, OL_Y1-0.2)           # lip spans: far side, pin side
U0, M0 = OL_X0-0.15, OL_X1+0.15                          # wall faces, 0.15 mm off the screen
J.append(clip(U0, +1, 0.65, JY0, 5.95, 1.25, *LF))       # USB end, rigid: tuck this end in first
J.append(clip(U0, +1, 0.75, 26.55, OL_Y1-0.2, 1.25, *LN))
J.append(clip(M0, -1, 0.50, JY0, 5.6, 0.9, *LF))         # module end, springy: click down
J.append(clip(M0, -1, 0.60, 25.2, OL_Y1-0.2, 0.9, *LN))
J.append(box(OL_X0-1.4, U0, 10.6, 21.9, zf-0.01, H+0.9))        # USB-end fence between levers
J.append(box(M0, OL_X1+1.1, 6.3, 24.5, zf-0.01, H+0.9))         # module-end fence
for (x0,x1) in ((OL_X0+0.5, OL_X0+3.2), (OL_X1-3.2, OL_X1-0.5)):    # stops on the pin edge
    J.append(box(x0, x1, OL_Y1+0.15, JY1, zf-0.01, H+0.9))
jig = U(J)
jig = jig - box(CAN[0]-0.4, CAN[1]+0.4, CAN[2]-0.4, CAN[3]+0.4, zb-1, zs)   # fitted pocket around the can
jig = jig - box(2.0, BX0+5.95+0.2, YC-4.75, YC+4.75, zb-1, zu)  # USB-C pocket; its back wall is the stop
jig = jig - box(BX0+5.95+1.25, 26.2, YC-6.0, YC+6.0, zb-1, zp)  # CP2102 + small parts
jig = jig - box(20.0, 26.4, YC-8.0, YC+6.0, zb-1, zp)           # AMS1117 regulator + big capacitor
jig = jig - box(0, 60, -5, ROWB+1.6, zb-1, zp)            # pin solder joints, far row
jig = jig - box(0, 60, ROWA-1.6, 45, zb-1, zp)            # pin solder joints, screen-pin row
# thin rims just outside the board edges so the pin pockets print as clean bridges
jig = jig + box(JX0, JX1, JY0, JY0+0.4, zb, zf) + box(JX0, JX1, JY1-0.4, JY1, zb, zf)
jig = jig - box(16.3, 27.4, ROWA-1.8, 40, zb-1, H+3)      # screen header + side access for the iron
# button levers: flat on the bed side, tip ends at the board edge
ROOT = {'BOOT':19.0, 'EN':14.5}
for nm,(bx,by) in BTN.items():
    jig = jig - box(3.0, ROOT[nm], by-2.1, by+2.1, zb-1, H+3)
    jig = jig + box(4.6, ROOT[nm]+0.6, by-1.5, by+1.5, zb, zb+LEV)
    # tapered root: 2 mm thick where it joins the jig, easing to the lever over 4 mm
    jig = jig + prism_xz([(ROOT[nm]-4.0, zb+LEV-0.01), (ROOT[nm]+0.6, zb+LEV-0.01), (ROOT[nm]+0.6, zf), (ROOT[nm], zf)], by-1.5, by+1.5)
jig = jig - box(OL_X0-1.06, OL_X0-0.5, 15.4, 16.7, H+0.4, H+1.0)   # notch marks the USB end
jig_base = jig.translate([0,0,ZB])                     # in case coordinates

# ---------------- trim gauge ----------------
g = box(0, 16, 0, 7, 0, 2.0)
for i in range(4): g = g - cyl(4.19+i*2.54, 3.5, -1, 3, 1.05, 24)
g = g + box(16, 26, 1.5, 5.5, 0, 1.2)
gauge = g

# ---------------- new lid from the verified v5.2 lid ----------------
lid_old = trimesh.load(S+'Tidbit-Case-slim-lid.stl'); lid_old.apply_translation(-lid_old.bounds[0])
L = tm2mf(lid_old)
# lid print frame -> closed position in base frame: rotate 180 about X, then move
L = L.rotate([180,0,0]).translate([0,36.6,22.0])
L = L - box(2.45, 54.15, 2.45, 34.15, 13.0, 20.4)             # drop old screen clips, lugs, pegs
D = 2.1                                                    # v3.4: +0.5 mm over v3.2 (v3.3 was +1 mm)
lower = L ^ box(-1,60,-1,40,0,19.5)
upper = (L ^ box(-1,60,-1,40,19.5,30)).translate([0,0,D])
fill  = U([(L ^ box(-1,60,-1,40,18.0,19.6)).translate([0,0,dz]) for dz in (1.0, D-0.1)])   # wall band to bridge the lift
lid = lower + upper + fill
CE = 20.4 + D                                               # new ceiling (23.0)
TOP = CE + 1.6
lid = lid + box(2.4, 44.0, 2.4, 34.2, CE, TOP)              # close old window + old flaps
# v3.5: stiffening bands inside the top of both long walls. The taller lid made the walls springier
# than the snap case's, so the snap let go too easily; these bring the free wall height back to the
# snap case's (~6.6 mm). They stay clear of the screen, jig hooks and button flaps.
RB = 20.3
lid = lid + box(OL_X0+0.8, OL_X1-0.4, 2.46, 3.65, RB, CE+0.01)    # far wall, between the screen hooks
lid = lid + box(OL_X1+1.6, 54.2, 2.4, 3.65, RB, CE+0.01)          # far wall, module end
lid = lid + box(7.2, 54.2, 32.95, 34.2, RB, CE+0.01)              # screen-pin wall
# window over the glass, chamfered on top
wx0,wx1,wy0,wy1 = HDR_C-13.4, HDR_C+12.6, 9.5, 24.5
win = mf.Manifold.extrude(mf.CrossSection([[ [wx0,wy0],[wx1,wy0],[wx1,wy1],[wx0,wy1] ]]), TOP-CE+0.2).translate([0,0,CE-0.1])
ch  = mf.Manifold.extrude(mf.CrossSection([[ [wx0,wy0],[wx1,wy0],[wx1,wy1],[wx0,wy1] ]]), 0.7, 0, 0, [1.0,1.0])
# simple chamfer: a slightly larger pocket on the top 0.5 mm
lid = lid - win - box(wx0-0.5, wx1+0.5, wy0-0.5, wy1+0.5, TOP-0.5, TOP+0.1)
# room for the screen's far edge (it hangs ~1 mm past the board edge)
lid = lid - box(OL_X0-1.2, OL_X1+1.2, 1.2, 2.46, 18.3, CE)
# clamp pads on the screen's corners (outside the glass)
OT = ZB + H + T_OL
for x0 in (OL_X0+0.8, OL_X1-3.2):
    for (y0,y1) in ((OL_Y0+0.3, OL_Y0+2.4), (OL_Y1-3.1, OL_Y1-0.3)):
        lid = lid + box(x0, x0+2.4, y0, y1, OT+0.8, CE+0.01)   # v3.3: 0.8 mm above the screen (was 0.15)
# flex buttons, hinged at the side walls, with pegs down to the jig's levers
TIP = ZB + zb + LEV + 0.6                                   # v3.3: 0.6 mm above the lever (was 0.15)
flaps = {'BOOT':(2.4, 12.0, 'lo'), 'EN':(20.6, 34.2, 'hi')}
fx0, fx1, sl = 2.9, 6.6, 0.45
for nm,(y0,y1,side) in flaps.items():
    by = BTN[nm][1]
    if side=='lo':
        cuts=[box(fx0-sl,fx0,y0,y1+sl,CE-0.1,TOP+0.1), box(fx1,fx1+sl,y0,y1+sl,CE-0.1,TOP+0.1), box(fx0-sl,fx1+sl,y1,y1+sl,CE-0.1,TOP+0.1)]
    else:
        cuts=[box(fx0-sl,fx0,y0-sl,y1,CE-0.1,TOP+0.1), box(fx1,fx1+sl,y0-sl,y1,CE-0.1,TOP+0.1), box(fx0-sl,fx1+sl,y0-sl,y0,CE-0.1,TOP+0.1)]
    for c in cuts: lid = lid - c
    lid = lid - box(fx0, fx1, y0 if side=='lo' else y0, y1, CE-0.1, CE+0.6)   # thin the flap to 1.0 mm
    px = 5.4                     # just outside the screen edge, over the lever tip
    # v3.2: rod was 1.6 mm and snapped at a layer line; now 2.2 mm with a cone flaring to 3.4 mm at the button
    lid = lid + cyl(px, by, TIP, CE+0.7, 2.2)
    # gusset along the flap (the flap is long in y but only 3.7 mm wide in x): 6 mm wide at the root, 3 mm tall
    gus = prism_xz([(by-3.0, CE+0.01), (by, CE-3.0), (by+3.0, CE+0.01)], -(px+1.1), -(px-1.1)).rotate([0,0,90])
    lid = lid + gus
    # finger dimple
    lid = lid - mf.Manifold.sphere(2.2, 40).translate([px, by, TOP+1.85])
lid_base = lid

base = tm2mf(trimesh.load(S+'Tidbit-Case-slim-bottom.stl'))
bt = trimesh.load(S+'Tidbit-Case-slim-bottom.stl'); base = base.translate(list(-bt.bounds[0]))

# ---------------- stand-in parts for clash checks ----------------
P = {}
P['pcb']    = box(BX0, BX1, YC-12.65, YC+12.65, ZB-1.6, ZB)
P['module'] = box(CAN[0]-0.8, BX1-0.6, YC-9.0, YC+9.0, ZB, ZB+1.0) + box(CAN[0], CAN[1], CAN[2], CAN[3], ZB, ZB+3.15)
P['usbc']   = box(BX0-1.4, BX0+5.95, YC-4.47, YC+4.47, ZB, ZB+3.2)
for nm,(bx,by) in BTN.items():
    P['btn_'+nm] = box(bx-1.75, bx+1.75, by-1.5, by+1.5, ZB, ZB+1.9)
P['parts']  = box(12.9, 18.3, YC-3.4, YC+2.1, ZB, ZB+0.9) + box(20.6, 25.5, YC-7.6, YC-2.4, ZB, ZB+1.8) + box(21.1, 25.5, YC-0.6, YC+2.6, ZB, ZB+1.9)  # CP2102, AMS1117, tantalum        # CP2102 / LDO / caps envelope
P['joints'] = U([cyl(pin(k), r, ZB, ZB+1.5, 2.2, 16) for k in range(1,20) for r in (ROWA,ROWB)])
P['oled']   = box(OL_X0, OL_X1, OL_Y0, OL_Y1, ZB+H, ZB+H+T_OL)
P['glass']  = box(GL[0], GL[1], GL[2], GL[3], ZB+H+T_OL, ZB+H+T_OL+1.45)
P['oled_comp'] = U([box(OL_X0+4.0, OL_X1-4.0, OL_Y0, OL_Y0+1.0, ZB+H-0.35, ZB+H), box(OL_X0+4.0, OL_X1-4.0, OL_Y0+1.0, OL_Y1, ZB+H-1.6, ZB+H), box(OL_X0, OL_X1, OL_Y0+4.0, OL_Y1-4.0, ZB+H-1.6, ZB+H)])  # parts + flex on the screen's back (all but the corners)
P['header'] = box(pin(6)-1.27, pin(9)+1.27, ROWA-1.27, ROWA+1.27, ZB+H-2.5, ZB+H)
P['opins']  = U([box(pin(k)-0.32, pin(k)+0.32, ROWA-0.32, ROWA+0.32, ZB+1.5, ZB+H-2.5) for k in (6,7,8,9)])
P['base']   = base
P['lid']    = lid_base
P['jig']    = jig_base
if __name__=='__main__':
    import itertools
    names=list(P)
    bad=[]
    for a,b in itertools.combinations(names,2):
        if {a,b} in ({'opins','joints'},{'opins','header'},{'header','oled'},{'oled','glass'},{'oled','oled_comp'},{'pcb','module'},{'pcb','usbc'},{'pcb','joints'},{'pcb','parts'},{'pcb','btn_BOOT'},{'pcb','btn_EN'},{'pcb','base'}): continue
        v=(P[a]^P[b]).volume()
        if v>1e-3: bad.append((a,b,round(v,3)))
    print('clashes:',bad)
    print('jig vol',round(jig.volume(),1),'lid vol',round(lid.volume(),1), 'lid genus', lid.genus())
    for n,m in (('jig',jig_base),('lid',lid_base)):
        b=m.bounding_box(); print(n,[round(v,2) for v in b])
    import pickle
    for n,m in (('Stack-Jig',jig),('Stack-Lid',lid_base),('Pin-Trim-Gauge',gauge)):
        mf2tm(m).export(f'{n}.stl')
    for k in ('lid','base','oled','glass','pcb','module','usbc'):
        print(k, 'clearance', round(P['jig'].min_gap(P[k],3),3))
    # whole assembly for previews
    for n in P: mf2tm(P[n]).export(f'asm_{n}.stl')
