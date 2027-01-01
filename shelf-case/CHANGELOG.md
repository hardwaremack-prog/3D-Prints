# The Shelf Case: change log

Snap-together case for the NodeMCU-32S with the OLED soldered on its pins (Tidbit Stacked Screen standard) + microSD module, with a pop-on cap that shields the SD card, EN/BOOT flex buttons and SHELF on the lid.

**✓ Verified working on the A1 mini** (2026-12-31): v7 printed on the A1 mini and confirmed working: the SD ledge prints clean, the SD cap clicks on and holds, the lid snaps on secure, and both EN and BOOT buttons press without the flaps breaking.

Page: https://hardwaremack-prog.github.io/3D-Prints/changelog.html?p=shelf-case

## v7 (2026-12-31 19:59 ET)

Verified on the A1 mini: v7 printed and confirmed working. SD ledge clean, SD cap holds, lid snaps on secure, EN and BOOT buttons work. The 3x plate is the same v7 parts but hasn't been test printed as a full plate.

## v7 (2026-12-29 09:31 ET)

NOT TEST PRINTED YET. From your v6 test print (lid snap good, SD ledge fixed): the BOOT button flap snapped off at its hinge when the lid was pushed on, and the SD cap was too loose. BOOT leg now has 0.2 mm of room above its switch like EN (before it sat right on the switch, so snapping the lid on bent the flap). Both button hinges are stronger: the thin part slopes in instead of a sharp step, and the slots end in small round holes so a crack can't start at a square corner. SD cap is tighter: click bumps 0.9 mm (was 0.65), less side play, harder-squeezing ribs. Lid and cap changed; the v6 base still fits, so the Lid + SD cap print is enough.

## v6 (2026-12-19 00:44 ET)

NOT TEST PRINTED YET. Fixed the real cause of the stringy SD ledge: on both the base and the lid it started more than 4 mm above the plate and stuck out 6 mm over nothing, so its first layer was printed in mid-air. It is now a solid block that starts right on the plate in both halves, with no overhang. The SD cap is redesigned to match: a front plate with two springy side arms that click onto the ends of the block, keys that stop it sliding up or down, plugs that fill the finger scoops, and a lip on each side to pull it off. Screen window, buttons, SHELF and card slot are unchanged. Base, lid and cap all changed: reprint all three, v5 and v6 parts don't mix.

## v5 (2026-12-18 17:15 ET)

New 3x plate, NOT TEST PRINTED YET: three full cases (3 bases, 3 lids, 3 SD caps) in one job, in PLA or PETG. It is a tight fit: parts sit 3.5 mm apart and 1.6 mm from the left and right edges, with no room for brims, so wash the plate with dish soap first. For PETG the 2x plate is the safer choice. Same v5 parts, nothing else changed.

## v5 (2026-12-14 17:35 ET)

Page picture and 3D view updated to v5: the 3D view now shows the case assembled with the cap on (flip to 'Parts as printed' with the arrows).

## v5 (2026-12-14 17:25 ET)

New print choices: Lid + SD cap only, Lid only, SD cap only, and Base only, each ready to send straight to the printer in PLA or PETG, alongside the full case and the 2x plate. Same v5 parts, nothing else changed.

## v5 (2026-12-14 17:15 ET)

From your v4 test print (buttons and screen confirmed good): the SD collar ledge on the base and lid now sticks out 6 mm (was 3), so the cap has twice as much to hold onto, with finger scoops top and bottom so you can still pinch the card out. The click bumps sit in matching grooves when the cap is fully on. BOOT leg moved 0.3 mm back toward the screen. SHELF is flipped the right way up, bigger (8.5 mm, was 7) and centred in the open area by the SD cap. Anti-string: the slicer now pulls the filament back on every move longer than 0.5 mm (before, moves under 2 mm had none, and the collar is full of short hops), and the PETG outer walls print slower. Base, lid and cap all changed: reprint all three.

## v4 (2026-12-14 14:55 ET)

From your v3 test print (screen and EN confirmed good): SHELF lettering is back on the lid, 0.6 mm deep, now built into the model so it can't drop out again. BOOT leg moved 0.5 mm toward the USB end. SD cap redesigned for a repeatable fit: click bumps now run the full collar height on both the base and lid halves (was base only) and stand out 0.8 mm; the cap slides on with 0.25 mm clearance so leftover fuzz can't jam it, and 6 small crush ribs inside give it a snug 0.15 mm squeeze. PETG files print at 240 C with no nozzle lift on travel (a big cause of PETG strings), 1.6 mm retraction and wipe. Base, lid and cap all changed: reprint all three.

## v3 (2026-12-14 07:50 ET)

From your v2 test print: screen window moved 1.5 mm away from the USB end. EN/BOOT legs moved 1.3 mm away from the USB end so they land on the switches, and made 0.1/0.2 mm longer so they reach. SD cap has a 0.5 mm lead-in at its mouth so it slides on past any leftover fuzz. PETG files re-sliced 10 degrees cooler after the first layer (245), with longer retraction (1.6 mm) plus wipe, to cut the strings around the SD collar.

## v2 (2026-12-14 01:40 ET)

Fitted to the screen as you actually mount it: soldered onto the ESP32 pins 6 mm up (Tidbit Stacked Screen standard), not centred in clips. Window moved 7 mm toward the USB end and 3 mm toward the SD side so it sits on the glass; lid 1.9 mm taller with corner pads over the screen and stiffening bands so it still snaps. EN/BOOT legs moved 1.7 mm toward the USB end and slimmed to 2 mm so they drop beside the screen edge onto the buttons. SD cap: click bumps 0.65 mm (was 0.4), snugger fit, thicker walls, so it stays on. Print files re-sliced with a slower (25 mm/s), wider and 5 degrees hotter first layer so the bottom lines fuse instead of looking stringy.

## v1 (2026-12-12 02:33 ET)

First version, based on the verified Tidbit case v5.1: 14 mm wider on the SD module side, a 15 x 9 mm card slot with a collar, and a pop-on cap (two click bumps, pull ridge) that covers the card. SHELF engraved on the lid.
