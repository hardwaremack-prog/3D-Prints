# Charles's 3D Prints

All my 3D printing projects in one place, designed for the **Bambu Lab A1 mini** (180 × 180 × 180 mm).

**Browse them here:** https://hardwaremack-prog.github.io/3D-Prints/

The page shows a preview of every project, its latest change and full history, download links, a 3D model you can spin, and a green **✓ Verified working with my 3D printer** check on prints that have actually come off the printer working.

| Project | Folder | Verified on my printer |
|---|---|---|
| Tidbit ESP32 + OLED Snap Case | [`tidbit-snap-case`](tidbit-snap-case) | ✓ Yes |
| The Shelf Case (ESP32 + OLED + microSD) | [`shelf-case`](shelf-case) | Testing |
| Plate Scraper | [`plate-scraper`](plate-scraper) | ✓ Yes |
| Heltec V3 Battery Snap Case | [`heltec-v3-case`](heltec-v3-case) | Testing |
| Heltec V4 GPS + SD Case | [`heltec-v4-gps-sd-case`](heltec-v4-gps-sd-case) | Testing |
| Heltec V4 Battery Snap Case | [`heltec-v4-case`](heltec-v4-case) | Testing |
| Light-Up Christmas Tree | [`christmas-tree`](christmas-tree) | ✓ Yes |
| Heltec Car Mounts | [`heltec-car-mounts`](heltec-car-mounts) | Not yet |
| Tidbit Computer 512K case, keyboard, mouse | [`tidbit-computer`](tidbit-computer) | Testing |
| Tidbit 2 Computer 32MB case (Waveshare ESP32-P4 7" touch board) | [`tidbit2-computer`](tidbit2-computer) | Not yet |
| Pi Mesh Backplane Case (Pi 400/500) | [`pi-mesh-case`](pi-mesh-case) | Not yet |
| A1 mini Poop Bin | [`poop-bin`](poop-bin) | ✓ Yes |
| Greenworks 80V Blower Fan (BLB479), 9 blades, with fit gauge | [`blb479-fan`](blb479-fan) | Testing |
| Greenworks 80V Blower Fan (BLB489), MakerWorld design re-sliced | [`greenworks-80v-fan`](greenworks-80v-fan) | Testing |
| LightShow16 Display Case | [`lightshow16-case`](lightshow16-case) | Not yet |
| TidyOS Pro XIAO Inline Case (screen soldered on, SD inside) | [`xiao-inline-case`](xiao-inline-case) | Testing |
| TidyOS Pro XIAO Case (XIAO ESP32S3 + LoRa + OLED) | [`xiao-case`](xiao-case) | Testing |
| Star Tree Topper | [`star-topper`](star-topper) | Not yet |

Each folder has a `CHANGELOG.md`, and the page has a **Change log** button per project.

## Which file do I use?

- **`.gcode.3mf`**: print-ready. Copy it to the top level of the printer's SD card and start it from the printer screen or Bambu Handy.
- **`.3mf` / `.stl`**: the model. Open it in Bambu Studio, pick the A1 mini and your filament, then slice and print.
- **`.py` / `.scad`**: the design source, for changing sizes.
- `tools_label_lid.py` engraves a label (like V3, V4, ESP32) into a lid's top.

## A1 mini Print Helper (Windows app)

<img src="print-helper/images/app-window.png" alt="The A1 mini Print Helper window" width="300" align="right">

A small app for the Windows PC that lets your iPhone (or the PC) send parts from the 3D Prints page straight to the A1 mini over Wi-Fi.

- **Print now** starts the print and confirms the printer really started.
- **Print queue**: line parts up; when one finishes, clear the plate and tap **Plate cleared, start next**.
- **Plate Builder**: mix parts from any projects on one plate in 3D, let it arrange them (or **Fill the rest**), and print them as one job.
- Live **Status** (% done, time left, layer, temperatures) and **Camera**.
- **Timelapses** of every print, one picture per layer, to play on your iPhone.
- Shows its version and updates itself: click **Update** in its window.

**Install:** [download Install-Print-Helper.cmd](https://hardwaremack-prog.github.io/3D-Prints/Install-Print-Helper.cmd) and open it on the Windows PC. If Chrome says the file type can be harmful, choose **Keep**; if Windows says "Windows protected your PC", click **More info**, then **Run anyway**. Or paste this into PowerShell:

```
irm https://hardwaremack-prog.github.io/3D-Prints/install-print-helper.ps1 | iex
```

Newest version: see [`print-helper/version.json`](print-helper/version.json). The app's code is in [`print-helper`](print-helper).

<br clear="right">

## Setting up printing

See the setup page: https://hardwaremack-prog.github.io/3D-Prints/install.html

## Keeping it up to date

Everything on the page comes from [`projects.json`](projects.json). Each project has:

- `changes`: newest first. Add a line here whenever a design changes.
- `verified`: `null` until a print is confirmed working, then `{"date": "YYYY-MM-DD", "note": "what worked"}`. That turns on the green check.
