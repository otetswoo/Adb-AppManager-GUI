<p align="center">
  <img src="https://raw.githubusercontent.com/otetswoo/Adb-AppManager-GUI/main/src/android_manager/ui/icons/icon-256.png" width="128" height="128" alt="Android App Manager">
</p>

<h1 align="center">Android App Manager</h1>

<p align="center">
  <b>Your Android apps, under control from your desktop.</b><br>
  Manage installed apps over ADB on Linux: browse, search, enable, disable, uninstall and export APKs — and mirror the device screen with scrcpy.
</p>

<p align="center"><b>English</b> · <a href="README.ru.md">Русский</a></p>

<p align="center">This application is developed in collaboration with <a href="https://multitool.works/">Multitool</a>.</p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-blue?style=flat-square" alt="License: MIT"></a>
  <a href="https://github.com/otetswoo/Adb-AppManager-GUI/actions/workflows/python-tests.yml"><img src="https://img.shields.io/github/actions/workflow/status/otetswoo/Adb-AppManager-GUI/python-tests.yml?branch=main&style=flat-square&label=CI" alt="CI"></a>
  <a href="https://www.python.org/"><img src="https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python 3.10+"></a>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Linux-555?style=flat-square&logo=linux&logoColor=white" alt="Linux">
  <a href="docs/building.md"><img src="https://img.shields.io/badge/DEB%20%7C%20RPM-555?style=flat-square" alt="DEB and RPM packages"></a>
  <img src="https://img.shields.io/badge/PyQt5-555?style=flat-square" alt="PyQt5">
  <img src="https://img.shields.io/badge/scrcpy-installed-555?style=flat-square" alt="scrcpy installed with the app">
</p>

## Build and run

Install or update from the latest GitHub release with one command — the script detects the distribution (DEB/RPM), installs the package and refreshes the icon caches:

```sh
curl -fsSL https://raw.githubusercontent.com/otetswoo/Adb-AppManager-GUI/main/instal.sh | bash
```

Use `--dry-run` to download the package and see what would be installed without changing the system, or `--help` for the options:
`curl -fsSL .../instal.sh | bash -s -- --dry-run`.

Requirements: Linux, Python 3.10+, PyQt5, `adb` (package `android-tools` on ALT Linux, `adb` on Debian/Ubuntu) and `scrcpy` for screen mirroring. Packages and `instal.sh` install `scrcpy` automatically; when running from source, install it separately.

Run from source:

```sh
git clone https://github.com/otetswoo/Adb-AppManager-GUI.git
cd Adb-AppManager-GUI
python3 -m pip install --user -r requirements.txt
python3 main.py
```

To build the packages, run `bash scripts/build_all.sh` (needs `dpkg-deb` and `rpmbuild`); see [docs/building.md](docs/building.md). Installation, removal and first-run details are in [docs/install.md](docs/install.md).

On the device, enable **Developer options → USB debugging** and confirm the authorization prompt on the phone screen when it appears.

## What it can do

**🪟 Interface**
- Adwaita-style interface matching current GNOME: flat headerbar, 12 px cards, 8 px controls, GNOME blue accent and matching light/dark palettes.
- Adwaita-styled controls: flat dropdowns with a chevron, rounded checkboxes with a check mark and flat toolbars.
- Device-first navigation: the home screen lists available devices; picking one opens a hub with three actions — **Device screen**, **Applications**, **Files**.
- Global header with theme and language selectors; each page has a back button and its own controls.
- Restrained dark/light theme in the style of the author's other desktop projects, with the choice remembered between runs. A matching palette and custom-drawn checkboxes keep controls readable in both themes.
- Automatic Russian/English language detection from the system locale; can be overridden in the header (`Auto / English / Русский`).
- Context menu on a package: copy package name, toggle its checkbox.

**📱 Devices**
- Home screen shows cards for devices connected over USB or already paired via `adb connect`: brand, model, Android version, serial number and a USB or Wi-Fi badge.
- **Refresh** rescans devices; a Wi-Fi bar on the same screen connects to a device with `adb connect` right from the application.
- **Find in network** discovers Wi-Fi ADB devices via mDNS (Android 11+ wireless debugging) and by scanning the local subnet (matching the interface netmask) on port `5555`; each result shows the device model/name and address, and clicking the row or its **Connect** button connects to the device. Manual IP entry remains available.

**🧩 Application list**
- Columns: application name (read from the APK manifest (AndroidManifest.xml) and resources on the device, cached in `~/.cache/adb-app-manager/labels.json`), package name, status icon (green check — enabled, red minus — disabled) and type icon (chip — system, person — user); both icons show tooltips on hover.
- Until a label is resolved, the name is derived from the package name; labels load in the background with progress in the status bar.

**🔍 Search and filters**
- Search matches both the application name and the package name; filters by app type (user/system) and status (enabled/disabled) work on the updated columns.

**✅ Batch operations**
- Checkboxes in the table for selecting several packages at once; a header checkbox and **Select all / Clear** buttons work on the currently visible rows after filtering.
- Bulk enable, bulk disable and bulk uninstall with a confirmation preview, progress bar and a per-item failure report.
- `Space` toggles the checkbox of the current row.
- **Package list…** opens a dialog for pasting package names as text (one per line, comma or space separated): found packages can be marked in the table or disabled/uninstalled right away; missing ones are listed.
- **Recommended** subsection (Phone / TV): useful apps as buttons with icons; click an app to confirm, download its APK and install it on the device.

**📦 APK files**
- Install an APK on the selected device (`adb install -r`).
- Export the base APK of a selected package to a local file.
- Export the app list as Markdown, JSON or CSV with labels, paths and UAD details — for AI analysis or external tools.

**📁 Files**
- Browse device storage over ADB: path bar with **Up**, quick roots (`/sdcard`, `/storage/emulated/0`, `/sdcard/Download`, `/sdcard/DCIM`, `/sdcard/Pictures`, `/`), current path and refresh; double-click folders to open them.
- Table of names, types, sizes and modification dates with multi-selection.
- **Preview** (or double-click a file): images, text, audio and video open in a preview dialog; audio and video use the built-in player, and the file can always be opened in an external application.
- **Save to PC** (single file to a chosen path, folders or several items into a directory), **Copy to device** (one or several files), **New folder**, **Rename**, recursive **Delete** with confirmation, progress and a per-item failure report.

**🖥️ Screen mirroring**
- The **Device screen** panel is shown directly on the device page: press **Show** to launch [scrcpy](https://github.com/Genymobile/scrcpy) in a separate window; the **⚙** button expands or collapses the mirroring options.
- While mirroring is running **Show** changes to **Stop**; stopping the session or closing the scrcpy window ends it and restores the saved device power settings.
- Options are collapsed by default: turn the phone screen off, keep the device awake, audio playback, show touches, auto quality by connection (USB: 8M / 1080p, Wi-Fi: 2M / 720p; enabled by default), video bitrate and max size. Changes apply to the next start; options are disabled while mirroring is running.
- If the device hardware video encoder fails to start (seen on some Android 9 panels), the app automatically retries with the software H.264 encoder and shows scrcpy's error message if the retry fails too.
- Mirroring works in a normal Wayland or X11 session — no `xdotool`, `wmctrl` or X11 plugin is required.
- Keyboard and mouse control work in the scrcpy window, as in the author's standalone scripts.
- UHID/SDK keyboard mode selection, buttons to open Android physical keyboard settings and switch the device layout (Ctrl+Space).

**📷 Webcam**
- The **Webcam** panel on the device page uses the phone camera through scrcpy: preview in a separate window, back/front camera choice, resolution and frame rate. Camera capture through scrcpy requires Android 12+; older devices show a clear explanation.
- Audio capture with a selectable source (device microphone or device audio), a separate **Play on PC** checkbox and optional recording with or without audio.
- Virtual Linux webcam output via `v4l2loopback` (`--v4l2-sink`) when scrcpy supports it and the `v4l2loopback` module is loaded.

**🗂️ Universal Android Debloater data**
- The details panel shows the UAD list, removal recommendation and description for known packages.
- The **Update UAD database** button downloads the latest list from the upstream UAD source into the user data directory and reloads package details without restarting.

**💻 Platform**
- Linux (X11 or Wayland session), Python 3.10+, PyQt5, `adb`, `scrcpy`; packages and `instal.sh` install `scrcpy` automatically.
- No configuration files to edit: theme and language are stored via QSettings (`~/.config/otetswoo/adb-app-manager.conf`).
- The main window uses a custom frameless Adwaita-style frame with a draggable header, window controls and edge resizing.

## Screenshots

<p align="center">
  <img src="docs/images/devices.png" width="600" alt="Devices home screen">
</p>

<p align="center">
  <img src="docs/images/device-menu.png" width="440" alt="Device hub: screen, apps, files">
  <img src="docs/images/files.png" width="440" alt="Files page">
</p>

<p align="center">
  <img src="docs/images/main-window.png" width="600" alt="Applications page, dark theme (English)">
</p>

<p align="center">
  <img src="docs/images/mirror.png" width="600" alt="Screen mirroring page with collapsed options">
</p>

<p align="center">
  <img src="docs/images/batch-dialog.png" width="520" alt="Package list batch input dialog">
</p>

<p align="center">
  <img src="docs/images/preview.png" width="520" alt="File preview dialog">
</p>

## Documentation

- [Install, update, remove](docs/install.md) · [Русский](docs/ru/install.md)
- [Usage and interface](docs/usage.md) · [Русский](docs/ru/usage.md)
- [Requirements, building, tests](docs/building.md) · [Русский](docs/ru/building.md)
- [Troubleshooting](docs/troubleshooting.md) · [Русский](docs/ru/troubleshooting.md)
- [Russian README](README.ru.md)
- [CHANGELOG.md](CHANGELOG.md) · [CONTRIBUTING.md](CONTRIBUTING.md) · [AUTHORS.md](AUTHORS.md) · [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)

## Contributing & thanks

Bugs and ideas: [issues](https://github.com/otetswoo/Adb-AppManager-GUI/issues). Rules and testing: [CONTRIBUTING.md](CONTRIBUTING.md).

Android App Manager is a fork of [Adb-AppManager-GUI](https://github.com/mehran-mousavi/Adb-AppManager-GUI) by Mehran Mousavi. The package data comes from the Universal Android Debloater project; see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

Author and maintainer: Vladimir Kalyuzhin ([otetswoo](https://github.com/otetswoo)).

## License

[MIT](LICENSE).
