# Tidbit Stacked Screen Case + Jig: change log

Full Tidbit case for the stacked screen: the v5 snap base, a matching lid, and a jig that sits on the NodeMCU ESP32 so the OLED solders straight onto its pins at a fixed 6 mm height.

Page: https://hardwaremack-prog.github.io/3D-Prints/changelog.html?p=tidbit-stacked-screen

## v3.6 (2026-12-16 23:14 ET)

New jig (v3.2), NOT TEST PRINTED YET. From the 3-pack test print: the jigs came off the plate, because they only touch it on a few thin strips. Every jig now has a 5 mm tear-off brim built in, and the first layer prints slower and a little hotter. Peel the brim off and trim around the two button levers before use. Screen clips redesigned, because the old ones never printed cleanly: lips now have a 45 degree underside instead of a flat shelf printed in mid-air, and the posts are wider. Tuck the screen in at the USB end, then click the other end down. Base and lid are unchanged (last confirmed working with the v3.3 print). The lid's EN/BOOT pegs press on the jig's levers, so they don't reach the buttons without a jig in the case.

## v3.5 (2026-12-12 23:49 ET)

Lid stays on better, like the Tidbit Snap Case: same snap rim, but the taller lid's long walls were springier and let the snap go too easily. Added stiffening bands inside the top of both long walls so the flexing part of the wall is back to the snap case's height. Clear of the screen, jig hooks and button flaps.

## v3.4 (2026-12-12 23:45 ET)

Lid height trimmed: now 0.5 mm taller than v3.2 instead of 1 mm (v3.3). Inside clearances from v3.3 kept. v3.3 verified working.

## v3.3 (2026-12-12 22:57 ET)

Lid 1 mm taller so it closes and stays snapped shut. Inside clearances opened up: screen pads 0.8 mm above the screen (was 0.15), button rods 0.6 mm above the jig levers (was 0.15). Added a lid-only print. Buttons confirmed working on v3.2.

## v3.2 (2026-12-12 21:20 ET)

Lid button rods made stronger after the reset (EN) rod snapped: 2.2 mm thick instead of 1.6, with a brace that widens to 6 mm where the rod meets the button flap. Lid only; base and jig unchanged.

## v3.1 (2026-12-12 21:12 ET)

Added a full-case plate (base + lid + jig). Jig button levers made thicker (1.0 mm, was 0.8) with a tapered 2 mm root; gap over the buttons unchanged. Jig fit confirmed OK on the board.

## v3 (2026-12-12 19:58 ET)

Jig now drops into a fitted pocket around the ESP32 module's metal can so it sits flat and can't shift, and a wall butts against the back of the USB-C port as a stop. Screen is held by end walls with hooks at all 4 corners: tuck it under the USB-end hooks, then press the other end down until it clicks. Screen size corrected to the datasheet (27.5 x 27.8 mm, 1.2 mm board), lid window and clamp pads moved to match.

## v2 (2026-12-12 19:19 ET)

Jig now covers the whole screen (26.5 mm wide) and holds it on 4 corner pads, with a 1.8 mm open pocket under the middle for the parts and flex cable on the screen's back. Button levers sit flat 0.3 mm above EN and BOOT instead of ~1 mm, end at the board edge instead of sticking out, and are longer so they flex easier. Lid button pegs moved to match. Thin edge rims so the pin-row pockets print as clean bridges.

## v1 (2026-12-12 12:47 ET)

First version. Jig rests on the ESP32 module and USB-C port and sets the screen 6.0 mm above the board, with the screen's GND on the 6th pin from the USB end. Two thin levers reach under the screen edge to EN and BOOT. New lid for the v5 base: window moved over the stacked screen, 1.6 mm taller, button pegs press the levers. Gauge trims the screen pins to 2 mm below the black plastic.
