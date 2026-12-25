# Usage and interface

Start the application with `python3 main.py` (source checkout) or `adb-appmanager` (installed package). On first start the interface language is chosen from the system locale (Russian or English) and the dark theme is applied.

## Navigation

The application is organised around devices:

1. **Devices home screen** — lists devices available for control as cards with brand, model, Android version, serial number and a **USB** or **Wi-Fi** badge. The **Refresh** button rescans devices, and the Wi-Fi bar connects to a device with `adb connect` (enter an address in `host:port` form, for example `192.168.1.50:5555`).
2. **Device hub** — opens after clicking a device card. Three cards offer **Device screen**, **Applications** and **Files**; the back button returns to the device list.
3. **Work pages** — each has a back button to the device hub. The global header always keeps the theme and language selectors.

The status bar shows the current operation, loaded item counts, batch progress and command errors.

## Connecting a device

1. Connect the device by USB with USB debugging enabled.
2. Wait for the authorization prompt on the phone and confirm it.
3. The device appears on the home screen; select it to open the hub.

Wireless devices already connected (`adb connect host:port`) are listed alongside USB devices. Wireless debugging or a previous `adb tcpip 5555` may be required on the phone.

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

The **Device screen** page configures and launches [scrcpy](https://github.com/Genymobile/scrcpy).

- Opening the page starts mirroring inside the main window immediately: the scrcpy window is embedded in the lower part of the page. Embedding requires the X11 platform plugin and `xdotool` or `wmctrl`. On GNOME Wayland the application selects `QT_QPA_PLATFORM=xcb` through XWayland automatically (even if `QT_QPA_PLATFORM=wayland` is set globally); set `ADB_APP_NATIVE_WAYLAND=1` to keep native Wayland (embedding will then be unavailable and only the separate window works).
- The **Show mirroring options** button expands the collapsed options block: **Turn phone screen off**, **Keep the device awake** (saves and restores `screen_off_timeout`, `stay_on_while_plugged_in` and Doze state around the session), **Play device audio**, **Show touches**, video bitrate (1M/2M/4M/8M, default 2M) and max size (480/720/1080/native, default 720). Changes apply to the next start.
- **Show in window** starts embedded mirroring manually (for example after stopping it), **Separate window** runs scrcpy as an ordinary window, **Stop mirroring** ends the session and restores the saved power settings.

If scrcpy is not installed the start buttons are disabled and a warning is shown.

## Language, theme, settings

- Language selector: `Auto` (system locale), `English`, `Русский`.
- Theme selector: dark or light.
- Both preferences are stored via QSettings in `~/.config/otetswoo/adb-app-manager.conf` and applied on the next start.
- Interface texts, status messages, dialogs and context menus are fully translated.
