import json, re, subprocess, hashlib, zipfile, io, sys, os, numpy as np, trimesh
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
P = os.environ.get("PROF_DIR", "prof/")   # Bambu Studio A1 mini start/end G-code templates
FIL = {
 "PETG": dict(temp=255, bed=70, maxvol=8, flow=0.95, fan_min=40, fan_max=90, slow=12, nofan=3, dens=1.27, ovfan=90, retract=1.2, rspeed=40, wipe=1, avoid=1),
 "PLA":  dict(temp=220, bed=65, maxvol=12, flow=0.98, fan_min=60, fan_max=80, slow=8, nofan=1, dens=1.24, ovfan=100),
}
start_t = open(os.path.join(P, "machine_start_gcode.gcode"), encoding="utf-8").read(); end_t = open(os.path.join(P, "machine_end_gcode.gcode"), encoding="utf-8").read()
def evalc(expr, V):
    e = re.sub(r"\[[a-z_0-9]+\]", "", expr).replace("&&"," and ").replace("||"," or ")
    e = re.sub(r"!(?!=)", " not ", e)
    return eval(e, {}, dict(V, true=True, false=False))
def fmt(x):
    if isinstance(x,bool): return str(x).lower()
    if isinstance(x,float): return f"{x:.4f}".rstrip('0').rstrip('.')
    return str(x)
def render(t, V):
    def ifblk(m):
        return m.group(2) if evalc(m.group(1), V) else (m.group(4) or "")
    t = re.sub(r"\{if ([^}]*)\}\n?(.*?)(\{else\}\n?(.*?))?\{endif\}\n?", ifblk, t, flags=re.S)
    t = re.sub(r"\{([^}]*)\}", lambda m: fmt(evalc(m.group(1), V)), t)
    t = re.sub(r"\[([a-z_]+)\]", lambda m: fmt(V[m.group(1)]), t)
    return t
def secs(t):
    return sum(int(v)*{"d":86400,"h":3600,"m":60,"s":1}[u] for v,u in re.findall(r"(\d+)([dhms])",t))

stl, label, fil, infill, rgb = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5]
F = FIL[fil]; os.makedirs("work", exist_ok=True); os.makedirs("out", exist_ok=True)
m = trimesh.load(stl)
if isinstance(m, trimesh.Scene): m = trimesh.util.concatenate(list(m.dump()))
if not os.environ.get("KEEP_POS"): m.apply_translation(-m.bounds[0] + [90 - m.extents[0]/2, 90 - m.extents[1]/2, 0])   # KEEP_POS: already arranged on the plate
m.export("work/plate.stl")
mn = m.bounds[0][:2]; mx = m.bounds[1][:2]; sz = mx - mn; zmax = m.bounds[1][2]
V = dict(filament_type=fil, bed_temperature_initial_layer_single=F["bed"], initial_no_support_extruder=0, initial_extruder=0,
         nozzle_temperature_initial_layer=F["temp"] + int(os.environ.get('FIRST_TEMP_ADD','0')), nozzle_temperature=F["temp"] + int(os.environ.get('BODY_TEMP_ADD','0')), nozzle_diameter=0.4,
         flush_volumetric_speeds=F["maxvol"], flush_temperatures=F["temp"], outer_wall_volumetric_speed=F["maxvol"],
         curr_bed_type="Textured PEI Plate", max_layer_z=round(zmax,2), spiral_mode=False, print_sequence="by layer")
s = start_t
for k,v in (("{first_layer_print_min[0]}",mn[0]),("{first_layer_print_min[1]}",mn[1]),("{first_layer_print_size[0]}",sz[0]),("{first_layer_print_size[1]}",sz[1])):
    s = s.replace(k, fmt(round(float(v),1)))
e = end_t.replace("{first_layer_center_no_wipe_tower[1]}", fmt(round(float((mn[1]+mx[1])/2),1)))
s = render(s, V); e = render(e, V)
left = re.findall(r"[\[{][a-z_]", s+e); assert not left, left
ini = f"""printer_technology = FFF
gcode_flavor = marlin2
bed_shape = 0x0,180x0,180x180,0x180
max_print_height = 180
nozzle_diameter = 0.4
filament_diameter = 1.75
use_relative_e_distances = 1
autoemit_temperature_commands = 0
machine_limits_usage = time_estimate_only
machine_max_acceleration_extruding = 10000
machine_max_acceleration_travelling = 10000
machine_max_acceleration_x = 20000
machine_max_acceleration_y = 20000
machine_max_feedrate_x = 500
machine_max_feedrate_y = 500
machine_max_feedrate_z = 30
gcode_label_objects = disabled
thumbnails =
start_gcode =
end_gcode =
layer_gcode = ;LAYER_CHANGE_MARK [layer_z]\\nG92 E0
retract_length = {os.environ.get('RETRACT', F.get('retract',0.8))}
retract_speed = {F.get('rspeed',30)}
retract_lift = {os.environ.get('RETRACT_LIFT','0.4')}
retract_layer_change = 1
retract_before_travel = {os.environ.get('RETRACT_MIN_TRAVEL','2')}
only_retract_when_crossing_perimeters = 0
external_perimeter_speed = {os.environ.get('EXT_PERIM_SPEED','100')}
wipe = {F.get('wipe',0)}
avoid_crossing_perimeters = {F.get('avoid',0)}
temperature = {F['temp'] + int(os.environ.get('BODY_TEMP_ADD','0'))}
first_layer_temperature = {F['temp'] + int(os.environ.get('FIRST_TEMP_ADD','0'))}
bed_temperature = {F['bed']}
first_layer_bed_temperature = {F['bed']}
extrusion_multiplier = {F['flow']}
filament_max_volumetric_speed = {F['maxvol']}
filament_density = {F['dens']}
filament_type = {fil}
cooling = 1
fan_always_on = 1
min_fan_speed = {F['fan_min']}
max_fan_speed = {F['fan_max']}
bridge_fan_speed = {F['ovfan']}
disable_fan_first_layers = {F['nofan']}
fan_below_layer_time = 60
slowdown_below_layer_time = {F['slow']}
min_print_speed = 15
layer_height = 0.2
first_layer_height = 0.2
perimeters = {os.environ.get('WALLS','3')}
top_solid_layers = 5
bottom_solid_layers = 4
fill_density = {infill}%
fill_pattern = gyroid
top_fill_pattern = monotonic
bottom_fill_pattern = monotonic
perimeter_speed = 150
infill_speed = 200
solid_infill_speed = 150
top_solid_infill_speed = 120
gap_fill_speed = 50
bridge_speed = 50
small_perimeter_speed = 50
first_layer_speed = {os.environ.get('FIRST_SPEED','40')}
travel_speed = 500
perimeter_acceleration = 5000
external_perimeter_acceleration = 4000
infill_acceleration = 10000
default_acceleration = 10000
first_layer_acceleration = 500
travel_acceleration = 10000
bridge_acceleration = 5000
support_material = {os.environ.get('SUPPORTS','0')}
support_material_auto = 1
support_material_style = organic
support_material_threshold = 35
support_material_contact_distance = 0.2
skirts = 0
brim_width = {os.environ.get("BRIM", "0")}
extrusion_width = 0.42
first_layer_extrusion_width = {os.environ.get('FIRST_WIDTH','0.5')}
external_perimeter_extrusion_width = 0.42
seam_position = aligned
complete_objects = 0
remaining_times = 1
"""
open("work/cfg.ini","w",encoding="utf-8").write(ini)
r = subprocess.run([os.environ.get("PRUSA_SLICER", "prusa-slicer"),"--export-gcode","--load","work/cfg.ini","--dont-arrange","work/plate.stl","--output","work/body.gcode"], capture_output=True, text=True)
if r.returncode: print(r.stdout[-2000:], r.stderr[-2000:]); sys.exit(1)
body = open("work/body.gcode", encoding="utf-8", errors="replace").read()
nlay = body.count(";LAYER_CHANGE_MARK")
def tm(rx): mm = re.search(rx, body); return mm.group(1).strip() if mm else "0"
ptime = tm(r"; estimated printing time \(normal mode\) = (.*)")
fmm = float(tm(r"; filament used \[mm\] = ([\d.]+)")); fg = float(tm(r"; filament used \[g\] = ([\d.]+)")); fcm = float(tm(r"; filament used \[cm3\] = ([\d.]+)"))
cnt = [0]
YC = round(float((mn[1]+mx[1])/2), 1)
def snap(z):
    return f"""; SKIPPABLE_START
; SKIPTYPE: timelapse
M622.1 S1 ; for prev firmware, default turned on
M1002 judge_flag timelapse_record_flag
M622 J1
G92 E0
G1 Z{z+0.4:.2f}
G1 X0 Y{YC} F18000 ; move to safe pos
G1 X-13.0 F3000 ; move to safe pos
M400
M1004 S5 P1  ; external shutter
M400 P300
M971 S11 C11 O0
G92 E0
G1 X0 F18000
G1 Z{z:.2f} F3000
M623
; SKIPPABLE_END"""
def lay(mt):
    n = cnt[0]; cnt[0] += 1; z = float(mt.group(1))
    out = f"; layer num/total_layer_count: {n+1}/{nlay}\n; update layer progress\nM73 L{n+1}\nM991 S0 P{n} ;notify layer change"
    return out + ("\n" + snap(z) if n > 0 else "")
body = re.sub(r";LAYER_CHANGE_MARK ([\d.]+)", lay, body)
body = re.sub(r"^M204 [PT](\d+)", r"M204 S\1", body, flags=re.M)
body = body.split("; prusaslicer_config = begin")[0]
body = re.sub(r"^M106 S([\d.]+)", lambda q: f"M106 S{round(float(q.group(1)))}", body, flags=re.M)
hdr = f"""; HEADER_BLOCK_START
; BambuStudio 02.00.00.00
; model printing time: {ptime}; total estimated time: {ptime}
; total layer number: {nlay}
; total filament length [mm] : {fmm:.2f}
; total filament volume [cm^3] : {fcm*1000:.2f}
; total filament weight [g] : {fg:.2f}
; filament_density: {F['dens']}
; filament_diameter: 1.75
; max_z_height: {zmax:.2f}
; filament: 1
; HEADER_BLOCK_END

; EXECUTABLE_BLOCK_START
"""
gc = hdr + s + "\n; MACHINE_START_GCODE_END\n" + body + "\n; MACHINE_END_GCODE_START\n" + e + "\n; EXECUTABLE_BLOCK_END\n"
xs=[];ys=[];zs=[]
for line in gc.splitlines():
    if line.startswith(("G0 ","G1 ")):
        for ax,v in re.findall(r"([XYZ])(-?[\d.]+)", line.split(";")[0]):
            (xs if ax=="X" else ys if ax=="Y" else zs).append(float(v))
print(f"{label}/{fil}: layers {nlay}, time {ptime}, {fg:.1f} g | X {min(xs)}..{max(xs)} Y {min(ys)}..{max(ys)} Zmax {max(zs)}")
print("  temps", sorted(set(re.findall(r"^\s*M10[49] S(\d+)", gc, flags=re.M)), key=int), "bed", set(re.findall(r"^M1[49]0 S(\d+)", gc, flags=re.M)))
assert max(xs) <= 185.5 and min(ys) >= -4.5 and max(ys) <= 185.5 and max(zs) <= 180
# thumbnail
fig = plt.figure(figsize=(5.12,5.12), dpi=100); ax = fig.add_subplot(projection='3d')
L = np.array([0.3,-0.5,0.8]); L /= np.linalg.norm(L); c = np.array([int(rgb[i:i+2],16)/255 for i in (0,2,4)])
sh = 0.35+0.65*np.clip(m.face_normals@L,0,1)
ax.add_collection3d(Poly3DCollection(m.vertices[m.faces], facecolors=np.c_[np.outer(sh,c),np.ones(len(sh))], edgecolors='none'))
ax.set_xlim(mn[0]-5,mx[0]+5); ax.set_ylim(mn[1]-5,mx[1]+5); ax.set_zlim(0,zmax); ax.set_box_aspect([mx[0]-mn[0]+10,mx[1]-mn[1]+10,zmax])
ax.view_init(25,-60); ax.set_axis_off(); fig.patch.set_alpha(0)
buf = io.BytesIO(); plt.savefig(buf,format="png",transparent=True); png = buf.getvalue(); plt.close()
gb = gc.encode(); md5 = hashlib.md5(gb).hexdigest().upper()
mf = io.BytesIO(); trimesh.Scene([m]).export(mf, file_type="3mf"); base = zipfile.ZipFile(io.BytesIO(mf.getvalue()))
slice_info = f"""<?xml version="1.0" encoding="UTF-8"?>
<config>
  <header>
    <header_item key="X-BBL-Client-Type" value="slicer"/>
    <header_item key="X-BBL-Client-Version" value="02.00.00.00"/>
  </header>
  <plate>
    <metadata key="index" value="1"/>
    <metadata key="printer_model_id" value="N1"/>
    <metadata key="nozzle_diameters" value="0.4"/>
    <metadata key="timelapse_type" value="0"/>
    <metadata key="prediction" value="{secs(ptime)}"/>
    <metadata key="weight" value="{fg:.2f}"/>
    <metadata key="outside" value="false"/>
    <metadata key="support_used" value="{'true' if os.environ.get("SUPPORTS","0")=="1" else 'false'}"/>
    <metadata key="label_object_enabled" value="false"/>
    <object identify_id="1" name="{label}" skipped="false" />
    <filament id="1" tray_info_idx="{'GFG99' if fil=='PETG' else 'GFL99'}" type="{fil}" color="#FFFFFF" used_m="{fmm/1000:.2f}" used_g="{fg:.2f}" />
  </plate>
</config>
"""
proj = json.dumps({"printer_model":"Bambu Lab A1 mini","printer_settings_id":"Bambu Lab A1 mini 0.4 nozzle","nozzle_diameter":["0.4"],
    "filament_type":[fil],"filament_settings_id":[f"Generic {fil} @BBL A1M"],"filament_colour":["#FFFFFF"],"curr_bed_type":"Textured PEI Plate",
    "layer_height":"0.2","print_settings_id":"0.20mm Standard @BBL A1M","nozzle_temperature":[str(F['temp'])],
    "textured_plate_temp":[str(F['bed'])],"printable_area":["0x0","180x0","180x180","0x180"],"printable_height":"180"}, indent=2)
ct = """<?xml version="1.0" encoding="UTF-8"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
 <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
 <Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>
 <Default Extension="png" ContentType="image/png"/>
 <Default Extension="gcode" ContentType="text/x.gcode"/>
</Types>"""
rels = """<?xml version="1.0" encoding="UTF-8"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
 <Relationship Target="/3D/3dmodel.model" Id="rel-1" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>
 <Relationship Target="/Metadata/plate_1.png" Id="rel-2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/thumbnail"/>
</Relationships>"""
os.makedirs(os.environ.get("OUTDIR","out"), exist_ok=True); name = os.path.join(os.environ.get("OUTDIR","out"), f"{label}-{fil}-A1mini.gcode.3mf")
with zipfile.ZipFile(name,"w",zipfile.ZIP_DEFLATED) as z:
    z.writestr("[Content_Types].xml", ct); z.writestr("_rels/.rels", rels)
    z.writestr("3D/3dmodel.model", base.read("3D/3dmodel.model"))
    z.writestr("Metadata/plate_1.gcode", gb); z.writestr("Metadata/plate_1.gcode.md5", md5)
    z.writestr("Metadata/plate_1.png", png); z.writestr("Metadata/plate_1_small.png", png)
    z.writestr("Metadata/slice_info.config", slice_info); z.writestr("Metadata/project_settings.config", proj)
print("  wrote", name, os.path.getsize(name)//1024, "KB")
