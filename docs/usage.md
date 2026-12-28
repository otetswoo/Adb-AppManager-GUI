# Usage and interface

Start the application with `python3 main.py` (source checkout) or `adb-appmanager` (installed package). On first start the interface language is chosen from the system locale (Russian or English) and the dark theme is applied.

## Navigation

The application is organised around devices:

1. **Devices home screen** — lists devices available for control as cards with brand, model, Android version, serial number and a **USB** or **Wi-Fi** badge. The **Refresh** button rescans devices, and the Wi-Fi bar connects to a device with `adb connect` (enter an address in `host:port` form, for example `192.168.1.50:5555`). The **Find in network** button searches the local network and lists discovered addresses for one-click connection.
2. **Device hub** — opens after clicking a device card. Three cards offer **Device screen**, **Applications** and **Files**; the back button returns to the device list.
3. **Work pages** — each has a back button to the device hub. The global header always keeps the theme and language selectors.

The status bar shows the current operation, loaded item counts, batch progress and command errors.

## Connecting a device

1. Connect the device by USB with USB debugging enabled.
2. Wait for the authorization prompt on the phone and confirm it.
3. The device appears on the home screen; select it to open the hub.

Wireless devices already connected (`adb connect host:port`) are listed alongside USB devices. Wireless debugging or a previous `adb tcpip 5555` may be required on the phone.

To avoid typing the IP address manually, press **Find in network**: the application queries mDNS announcements of wireless debugging (`adb mdns services`, Android 11+ with Wireless debugging enabled) and scans the local subnet (matching the interface netmask) for the default ADB port `5555` (devices after `adb tcpip 5555`). Discovered addresses are shown in a list below the Wi-Fi bar; click an address to connect. Manual IP/port entry remains available for devices that do not respond to discovery (for example, on networks with client isolation).

## Applications

The **Applications** page shows the package table, filter bar and details panel for the selected device.

- **Columns**: application name, package name, status icon (green check — enabled, red minus — disabled) and type icon (chip — system, person — user); hovering an icon shows the textual status/type.
- **Application names** are read from each APK's `AndroidManifest.xml` and `resources.arsc` on the device, loaded in the background (progress in the status bar) and cached in `~/.cache/adb-app-manager/labels.json`. Until a label is resolved, a name derived from the package is shown.
- **Search** filters by substring of the application name or package name, case-insensitively and with a 200 ms debounce.
- **Filters** combine with the search: type (user/system) and status (enabled/disabled).
- **Selection** is kept in checkboxes and survives filtering: checked packages remain selected after narrowing the filter, and bulk actions include hidden checked packages. The counter in the action bar shows the total checked count.
- Check a row by clicking its checkbox, pressing `Space`, using the context menu, or the header checkbox; **Select all / Clear** apply to visible rows.
- **Details panel** on the right shows the package name, status badge, type badge, APK path and, when available, Universal Android Debloater data: list, removal recommendation and description.
- **Enable / Disable** run `pm enable` / `pm disable-user` for the current user; **Uninstall** asks for confirmation, warns about system apps and runs `pm uninstall --user 0`.
- Batch operations run sequentially with progress in the status bar and a failure report at the end.
- **Package list…** opens a dialog for pasting package names as text (one per line, comma or space separated). Found packages are marked in the table or can be disabled/uninstalled right away; missing names are listed separately.
- **Install APK** runs `adb install -r`; **Export APK** requires exactly one checked package (or a highlighted row) and saves the base APK locally.
- **Export list** saves all loaded packages as Markdown, JSON or CSV (the format follows the file extension) with device details, labels, paths and UAD data — suitable for AI analysis or external processing. The **Update UAD database** button refreshes the UAD reference from its upstream source.

## Files

The **Files** page browses device storage over ADB.

- The path bar contains **Up**, quick roots (`/sdcard`, `/storage/emulated/0`, `/sdcard/Download`, `/sdcard/DCIM`, `/sdcard/Pictures`, `/`), the current path and **Refresh**.
- Double-click a folder to enter it; **Up** goes to the parent directory. The table shows name, type, size and modification date; multiple items can be selected.
- **Preview** (or double-click a file) downloads the file to a temporary folder and opens it: images are scaled to fit, text files are shown in a read-only viewer, audio and video are played with the built-in Qt Multimedia player when available. The dialog always offers **Open in external application** for the system default player.
- **Save to PC**: a single file is saved to the chosen path; a folder or several items are pulled into the chosen local directory.
- **Copy to device**: choose one or several local files; they are pushed into the current device directory.
- **New folder** creates a directory in the current path; **Rename** renames one selected item; **Delete** asks for confirmation and removes selected files/folders recursively.
- Names cannot contain `/` and cannot be `.` or `..`. Operations show progress and a per-item failure report.

## Screen mirroring

The **Device screen** panel on the device page configures and launches [scrcpy](https://github.com/Genymobile/scrcpy) in a separate window.

- **Show** starts scrcpy in a separate window; while mirroring is running the button changes to **Stop**.
- The **⚙** button expands or collapses the mirroring options (collapsed by default): **Turn phone screen off**, **Keep the device awake** (saves and restores `screen_off_timeout`, `stay_on_while_plugged_in` and Doze state around the session), **Play device audio**, **Show touches**, **Auto quality by connection** (USB: 8M / 1080p, Wi-Fi: 2M / 720p; enabled by default), video bitrate (1M/2M/4M/8M, default 2M) and max size (480/720/1080/native, default 720).
- Options are disabled while mirroring is running; changes apply to the next start. Stopping the session or closing the scrcpy window restores the saved power settings.
- Leaving the device page stops the mirroring session; switching to Applications or Files keeps the separate scrcpy window running.
- **Keyboard**: **Physical (UHID)** mode forwards physical key presses (all characters, including Cyrillic), but the layout is chosen on the device. Add Russian and English layouts in Android's physical keyboard settings — the **Keyboard settings** button opens that page on the device, and **Switch layout** sends Ctrl+Space. **Text (SDK)** mode sends characters according to the computer layout but is limited to ASCII; switching the host layout does not change the Android layout in UHID mode.

If scrcpy is not installed the **Show** button is disabled and a warning is shown. Packages and `instal.sh` install scrcpy automatically.

## Webcam

The **Webcam** panel on the device page uses the phone camera through scrcpy and, when v4l2loopback is available, exposes it as a virtual Linux webcam.

- **Start camera** opens the camera preview in a separate scrcpy window; the **⚙** button expands the options.
- You can choose the camera (back/front), resolution (device default or 640×480, 1280×720, 1920×1080), rotation (auto: 90° for the back camera and 270° for the front camera, or manual 0/90/180/270°) and frame rate (15/30/60).
- **Capture audio** enables audio capture (device microphone or device audio). **Play on PC** enables monitoring on the computer; uncheck it to record audio to a file silently. Audio capture usually requires Android 11+.
- **Record to file** sets the output path; the recording contains audio only when audio capture is enabled.
- **Virtual webcam (v4l2loopback)** adds `--v4l2-sink` and streams to `/dev/videoN` so browsers and video-call apps can select it. This requires scrcpy with `--v4l2-sink` support and a loaded `v4l2loopback` module (see [troubleshooting.md](troubleshooting.md#webcam-does-not-appear-in-a-virtual-camera)). The scrcpy preview window keeps working.
- Leaving the device page stops the camera session.

## Language, theme, settings

- Language selector: `Auto` (system locale), `English`, `Русский`.
- Theme selector: dark or light.
- Both preferences are stored via QSettings in `~/.config/otetswoo/adb-app-manager.conf` and applied on the next start.
- The main window uses its own frameless Adwaita-style frame: the header is draggable, double-click toggles maximize, minimize/maximize/close controls sit on the right, and window edges resize it.
- Interface texts, status messages, dialogs and context menus are fully translated.
