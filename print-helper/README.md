# A1 mini Print Helper

Lets your iPhone send ready-to-print files from the 3D Prints page to the printer over Wi-Fi.

## Set up (once, on the Windows PC)
1. Open PowerShell and run:
   ```
   irm https://hardwaremack-prog.github.io/3D-Prints/install-print-helper.ps1 | iex
   ```
   It installs Python if needed, puts the helper in `%USERPROFILE%\PrintHelper`, adds a Desktop shortcut, and starts it. (Or unzip Print-Helper.zip and double-click **start-print-helper.bat**.)
2. If Windows asks whether to allow Python on private networks, choose **Allow**.
3. The window shows an address like `http://192.168.1.20:8800`. Open it on your iPhone.
4. Tap **Settings** and enter the printer's IP address and access code (printer screen: Settings → WLAN). Tap **Test connection**.
5. On the 3D Prints page, type the same address into **Print Helper address** (under "From your iPhone"). Add the page to your Home Screen for one-tap access.

## Use
Tap **iPhone → printer** on a part. The file goes onto the printer's SD card. Start it on the printer screen (SD card files) or in Bambu Handy under the printer's storage.

The helper must be running (leave its window open) and the iPhone must be on your home Wi-Fi.

The **Print Helper window** shows its version, the address to open on your iPhone, recent activity and an **Update** button (also on the iPhone page: "Check for updates" at the bottom). Updates keep your printer settings.

**Print now** copies the file and starts printing in one tap. It needs the serial number in Settings and the printer in LAN Only + Developer Mode, which turns off Bambu Handy and the cloud.

## Status, camera and timelapses
- **Print now** waits until the printer itself reports it's getting ready or printing, then shows **✓ Confirmed**.
- **Status** shows what the printer is doing, % done, time left, layer and temperatures (refreshes every 10 s).
- **Camera** shows the printer camera live.
- **Timelapses**: while the helper is running it saves one camera picture per layer of every print and plays them back as a timelapse on your iPhone. They're kept in the `timelapses` folder next to the helper (the newest 30). The printer's own timelapse videos (.avi) can be downloaded from the same page.

These need the printer in LAN Only + Developer Mode and the serial number in Settings.

## Print queue
- Tap **Queue** on parts (on the Prints page, or **Add to queue** after a Send) to line them up. Each one is copied to the SD card right away.
- The **Queue** page shows the order: move parts up or down, remove them, or retry one that didn't copy.
- When a print finishes, take it off the plate, then tap **Plate cleared, start next** on the iPhone page or in the app window. The next print starts with the same ✓ confirmation as Print now.
- The helper never starts the next print by itself: the A1 mini can't clear its own plate. The queue is saved in `queue.json`, so it survives restarts and updates.

## Plate Builder
Mix parts from any project on one plate and print them as one job: the **Plate Builder** tab in the helper.
- Tap **+** on parts (any project, any number). They're arranged on a 3D view of the A1 mini plate as you go; when a new part doesn't fit in the gaps, it **thinks**: tries dozens of orders and turns and keeps the best.
- Each part says **fits** or **no room** for one more. **Fill the rest** keeps adding copies of what's on the plate until nothing else fits.
- **Make print file** slices the plate on the PC (same settings as the 3D Prints files), then **Print now**, **Add to queue** or **Send to SD card**.
- First time only: **Set up slicing** downloads PrusaSlicer 2.7.2 (portable, into the helper folder, no admin), Bambu's A1 mini start/end G-code and a few Python parts.
- Parts keep 6 mm apart and away from the back-right corner where the A1 mini parks.

