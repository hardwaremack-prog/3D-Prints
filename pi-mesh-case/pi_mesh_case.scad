// Pi Mesh Backplane v1 - 3D printed stand/case
// Sits behind a Raspberry Pi 400 / 500. The PCB stands upright, Heltec V4
// OLED faces you through the front window, antenna points straight up.
//
// Print: front_shell() face-down (front panel on the bed), no supports.
//        back_cover() flat side down, no supports.
// Choose the part with:  openscad -D 'part="shell"'  or  -D 'part="back"'
part = "both";           // "shell", "back", "both"

$fn = 64;

// ---------- key dimensions (mm) ----------
pcb_w = 106;  pcb_h = 60;  pcb_t = 1.6;
wall = 2.2;
side_clr = 2.0;          // gap PCB edge -> side walls (speaker wires pass here)
top_clr = 0.4;           // PCB top edge sits right under the top wall (switch)
riser = 22;              // empty space under the PCB so the screen clears the keyboard
front_gap = 18;          // front panel inner face -> PCB front (Heltec stack ~15 mm)
back_gap = 24;           // PCB back -> back cover (IDC plug, amp, battery)

in_w = pcb_w + 2*side_clr;
in_h = pcb_h + top_clr + riser;
out_w = in_w + 2*wall;
out_h = in_h + 2*wall;
depth = wall + front_gap + pcb_t + back_gap;   // shell depth (open back)

// PCB coords: x right, y DOWN from PCB top-left, seen from the front.
// The viewer stands at -z, so "right" as seen from the front is -x.
function cx(px) = out_w - wall - side_clr - px;
function cy(py) = out_h - wall - top_clr - py;
pcb_z = wall + front_gap;                       // PCB front face

// features (PCB coordinates)
heltec = [3.2, 8.2, 56.0, 34.6];   // window x0,y0,x1,y1 (Heltec board + margin)
spk_c  = [84, 31];                 // speaker centre
spk_d  = 40;                       // 40 mm speaker
sw_x   = 63.5;                     // power switch actuator
sma_x  = 75;                       // SMA bulkhead for the 915 MHz antenna
holes  = [[3.5,3.5],[102.5,3.5],[3.5,56.5],[102.5,56.5]];
batt   = [50, 34, 10];             // 103450-size 1S LiPo (2000 mAh)

module rbox(s, r=2) {
    hull() for (x=[r, s[0]-r], y=[r, s[1]-r]) translate([x,y,0]) cylinder(r=r, h=s[2]);
}

module front_shell() {
    difference() {
        union() {
            difference() {
                rbox([out_w, out_h, depth], 3);
                translate([wall, wall, wall]) cube([in_w, in_h, depth]);
            }
            // PCB standoffs (M2.5 self-tapping, 2.1 mm pilot)
            for (h = holes) translate([cx(h[0]), cy(h[1]), 0])
                difference() { cylinder(d=6, h=pcb_z); translate([0,0,wall+0.6]) cylinder(d=2.1, h=pcb_z); }
            // speaker retaining ring
            translate([cx(spk_c[0]), cy(spk_c[1]), 0]) difference() {
                cylinder(d=spk_d+4, h=wall+4);
                cylinder(d=spk_d+0.6, h=wall+5);
            }
            // back-cover screw blocks on the side walls (behind the PCB)
            for (x = [wall, out_w-wall-6]) translate([x, out_h/2-4, pcb_z+pcb_t+2])
                cube([6, 8, depth-(pcb_z+pcb_t+2)]);
        }
        // re-open standoff pilots + speaker centre
        for (h = holes) translate([cx(h[0]), cy(h[1]), wall+0.6]) cylinder(d=2.1, h=pcb_z);
        // Heltec window with chamfer
        hull() {
            translate([cx(heltec[2]), cy(heltec[3]), wall-0.01])
                cube([heltec[2]-heltec[0], heltec[3]-heltec[1], 0.02]);
            translate([cx(heltec[2])-1.5, cy(heltec[3])-1.5, -0.01])
                cube([heltec[2]-heltec[0]+3, heltec[3]-heltec[1]+3, 0.02]);
        }
        translate([cx(heltec[2]), cy(heltec[3]), -1])
            cube([heltec[2]-heltec[0], heltec[3]-heltec[1], wall+2]);
        // speaker grille (hex pattern inside a 34 mm circle)
        translate([cx(spk_c[0]), cy(spk_c[1]), -1])
            for (i=[-6:6], j=[-6:6]) {
                p = [i*4.2 + (j%2)*2.1, j*3.64];
                if (norm(p) < 16) translate(p) cylinder(d=3, h=wall+2, $fn=6);
            }
        // power switch: slot through the top + finger recess
        translate([cx(sw_x)-4.5, out_h-wall-1, pcb_z-5.5]) cube([9, wall+2, 5.5]);
        translate([cx(sw_x)-8, out_h-1.2, pcb_z-9]) cube([16, 2, 10]);
        // SMA bulkhead hole on top (antenna straight up)
        translate([cx(sma_x), out_h-wall-1, wall+front_gap/2]) rotate([-90,0,0])
            cylinder(d=6.6, h=wall+2);
        // back-cover screw holes
        for (x = [wall+3, out_w-wall-3]) translate([x, out_h/2, depth-12]) cylinder(d=2.1, h=13);
        // label on the riser
        translate([out_w/2, wall+riser/2, 0.6]) rotate([0,180,0])
            linear_extrude(1) text("PI MESH", size=7, halign="center", valign="center",
                                   font="Liberation Sans:style=Bold");
    }
}

if (part == "shell") front_shell();
else if (part == "back") back_cover_raw();
else {
    front_shell();
    translate([out_w + 10, 0, 0]) back_cover_raw();
}

// Back cover, modelled in print orientation (outside face on the bed).
// Flipped onto the case, model x = out_w - case x, so PCB x maps to out_w - cx(px).
module back_cover_raw() {
    difference() {
        union() {
            rbox([out_w, out_h, wall], 3);
            translate([wall+0.3, wall+0.3, wall]) difference() {
                cube([in_w-0.6, in_h-0.6, 3]);
                translate([1.6, 1.6, -1]) cube([in_w-3.8, in_h-3.8, 5]);
                translate([-1, out_h/2-wall-0.3-4.5, -1]) cube([8, 9, 5]);
                translate([in_w-0.6-7, out_h/2-wall-0.3-4.5, -1]) cube([8, 9, 5]);
            }
            // battery pocket, seen from the front it is behind PCB x 6..58, y 8..44
            translate([out_w - cx(6), cy(44), wall]) difference() {
                cube([batt[0]+3.2, batt[1]+3.2, 6]);
                translate([1.6,1.6,-1]) cube([batt[0]+0.4, batt[1]+0.4, 8]);
                translate([batt[0]-8, -1, 2]) cube([10, 5, 8]);   // lead exit toward the JSTs
            }
        }
        for (x = [wall+3, out_w-wall-3]) translate([x, out_h/2, -1]) {
            cylinder(d=2.8, h=wall+5);
            cylinder(d=5, h=1.4);
        }
        // ribbon exit behind the IDC header (PCB x 14..76, y 46..58)
        translate([out_w - cx(14), cy(58.5), -1]) cube([62, 13, wall+6]);
        // vents behind the amp / speaker side
        for (i=[0:6]) translate([out_w - cx(66) + i*5, cy(44), -1]) cube([2.4, 30, wall+6]);
    }
}
