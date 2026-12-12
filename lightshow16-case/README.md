# LightShow16 display case

Snap-together case for the 38-pin ESP32 NodeMCU (USB-C) with the 16 LEDs of
[ESP32-LightShow16](https://github.com/hardwaremack-prog/ESP32-LightShow16) in a ring on the lid.

- **Base:** the board rests on two end ledges with fences, so it can't slide. It has room underneath for the header pins, a USB-C opening, floor vents and a pry notch.
- **Cover:** 16 LED holes, 9 along the GPIO 23…4 header and 7 along the GPIO 13…32 header, each next to its own pin. It also has two pen holes for EN and BOOT, a bar that holds the board down, and "LightShow16" engraved on top.
- **Size:** 67.8 × 49.8 × 27.6 mm. Both parts print on one plate with no supports, in about 70 minutes and 32 g.

## Wiring (ring order)
![Ring wiring](images/wiring-ring.svg)

| # | LED | Pin | Resistor |
|---|-----|-----|----------|
| 1 | Red | GPIO 23 | 150 Ω |
| 2 | Red | GPIO 22 | 150 Ω |
| 3 | Orange | GPIO 21 | 150 Ω |
| 4 | Orange | GPIO 19 | 150 Ω |
| 5 | Yellow | GPIO 18 | 150 Ω |
| 6 | Yellow | GPIO 5 | 150 Ω |
| 7 | Chartreuse | GPIO 17 | 150 Ω |
| 8 | Chartreuse | GPIO 16 | 150 Ω |
| 9 | Green | GPIO 4 | 33 Ω |
| 10 | Green | GPIO 13 | 33 Ω |
| 11 | Blue | GPIO 14 | 33 Ω |
| 12 | Blue | GPIO 27 | 33 Ω |
| 13 | Pink | GPIO 26 | 33 Ω |
| 14 | Pink | GPIO 25 | 33 Ω |
| 15 | White | GPIO 33 | 33 Ω |
| 16 | Warm white | GPIO 32 | 33 Ω |

For the chase to run around the ring in this order, the firmware's pin list must match this table. That's the `PINS` line in `LightShow16.ino`:
`{23, 22, 21, 19, 18, 5, 17, 16, 4, 13, 14, 27, 26, 25, 33, 32}`.

## Putting it together
1. Push each LED up through its hole from inside the cover, long leg toward the board. The LED's rim stops against the lid.
2. Put the board in the base, chip side up, with USB-C at the opening. It drops between the fences onto the ledges.
3. Solder each LED: GPIO pin → resistor → long leg. Join all the short legs with one bare wire to GND.
4. Fold the wires in and press the cover down until the four bumps click.

Change sizes in `build.py`, then run `python3 build.py`.
