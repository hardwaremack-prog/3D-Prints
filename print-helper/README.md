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

**Print now** copies the file and starts printing in one tap. It needs the serial number in Settings, and the printer is in LAN Only + Developer Mode, which turns off Bambu Handy and the cloud. Leave it off unless you want that trade.
