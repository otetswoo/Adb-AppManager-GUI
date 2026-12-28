# Changelog

All notable changes to Android App Manager are documented in this file.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/);
versions use [Semantic Versioning](https://semver.org/).

## [0.9.2] — 2026-12-28

### Added
- **Find in network** now shows device names/models next to addresses: mDNS service names and ADB model queries (`ro.product.model` / `ro.product.manufacturer`) for subnet devices.
- Discovered device rows are clickable and include a **Connect** button; clicking starts `adb connect` and refreshes the device list.
- Screen mirroring automatically retries with the software H.264 encoder (`OMX.google.h264.encoder`) when the device hardware encoder fails, and remembers this choice for the current device.
- Camera panel detects Android versions below 12 and explains that scrcpy camera capture requires Android 12+.

### Fixed
- Fixed `QThread: Destroyed while thread is still running` crashes when closing the app or switching pages while ADB commands, network discovery, label/UAD downloads, recommended-app installation or camera/mirroring sessions are running.
- ADB and batch workers now terminate their child process on cancellation; mDNS discovery can be cancelled promptly; background threads are waited for or safely detached until `finished`.
- Screen mirroring no longer fails silently with “finished (code 2)” and no window: scrcpy output is captured, encoder failures trigger the software fallback, and remaining errors show the actual scrcpy message.
- Camera failures show the last scrcpy error line instead of only an exit code.

### Changed
- README screenshots and previews updated for the current interface.
- Documentation updated for version 0.9.2 and network discovery/device names.

## [0.9.1] — 2026-12-28

### Added
- Application version is now shown in the bottom-right corner of the status bar.

### Fixed
- Fixed a crash (SIGABRT) when moving the mouse or resizing the frameless window near its edges: `WindowRoot._update_cursor()` mixed `int` and `Qt.Edges` flags.
- **Find in network** now scans the local subnet using the actual interface netmask instead of a hardcoded `/24`, so ADB devices on larger subnets (for example `/22`) are discovered.

### Changed
- Documentation updated to describe subnet discovery using the interface netmask.

## [0.9.0] — 2026-12-27

### Added
- **Find in network** button on the Devices screen: discovers Wi-Fi ADB devices via mDNS (`adb mdns services`, Android 11+ wireless debugging) and by scanning the local `/24` subnet on port `5555` (`adb tcpip 5555`). Found addresses are listed under the Wi-Fi bar and connect with one click; manual IP entry remains available.
- **Update UAD database** button on the Applications page: downloads the latest `uad_lists.json` from the UAD upstream source in a background thread, validates it, atomically saves it to the user data directory and reloads package details without restarting. A failed or invalid download keeps the existing database intact.
- **Export list** on the Applications page: saves all loaded packages as Markdown, JSON or CSV with device metadata, labels, paths and UAD details for AI analysis or external tools.
- **Webcam** panel on the device page: camera preview in a separate scrcpy window, back/front camera, resolution and FPS settings, audio capture source, PC monitoring toggle, file recording and optional v4l2loopback virtual camera output.
- Adwaita-style frameless main window: custom draggable title bar, minimize/maximize/close buttons, rounded border and edge resizing.

### Fixed
- Removed duplicated download status in the Recommended subsection: status is now shown only in the main window status bar, and the local progress bar shows percentage graphically only.
- UAD updater now accepts both the current upstream JSON object keyed by package name and the legacy JSON array format, so database updates from the upstream source work again.
- Camera preview now applies the correct video orientation: automatic 90°/270° rotation for back/front cameras with a manual rotation override in the camera options (fixes the 90° rotated camera view).
- Window controls are now drawn as GNOME/Adwaita-style circular symbolic buttons (minimize, maximize/restore, close) instead of text glyphs.
- Fixed a crash when stopping or closing a camera/mirroring session whose scrcpy process did not exit on SIGTERM: shutdown now escalates to SIGKILL and detaches stubborn QThreads instead of destroying a running thread.
- Screen mirroring: added keyboard mode selection (UHID physical / SDK text), a button to open Android physical keyboard settings and a **Switch layout** button that sends Ctrl+Space to the device; the panel explains that UHID uses the Android keyboard layout.

### Changed
- Release packages (`.deb`/`.rpm`) are now written to the `releases/` directory; build scripts, documentation and the root `.gitignore` were updated accordingly. The project root no longer stores release artifacts.

## [0.8.0] — 2026-12-25

### Added
- Automatic screen mirroring quality by connection type: USB uses 8M / 1080p, Wi-Fi uses 2M / 720p. **Auto quality by connection** is enabled by default in the mirroring options; disabling it restores manual bitrate and max-size selection.
- README note that the application is developed in collaboration with [MultiTool](https://multitool.works/).

## [0.7.0] — 2026-12-25

### Added
- USB debugging / Developer options hint on the devices screen (RU/EN).
- Redesigned modern application icon (SVG source and 16–512 px PNGs) installed into all hicolor icon sizes; desktop file now uses the extension-less icon name.
- **Recommended** subsection in Applications with **Phone** and **TV** categories: buttons with app icons and descriptions, each downloads the latest APK for the device architecture and installs it after confirmation with progress feedback.
- Catalog of 10 phone apps and 4 TV apps (including SolaTV direct download), bundled icons and tests for asset selection, categories and install flow.

### Fixed
- App icon and desktop identity unified as `adb-app-manager`: desktop file renamed to `adb-app-manager.desktop`, icons installed in all hicolor sizes (16–512 px), Wayland app_id and X11/XWayland `WM_CLASS` match `StartupWMClass`, the window icon prefers the installed theme icon, and package scripts refresh icon caches.
- Package builds now install the new icon set and no longer include `__pycache__`/`.pyc`.

## [0.6.0] — 2026-12-25

### Added
- Inline **Device screen** panel on the device page with **Show**/**Stop** buttons and a gear button that expands mirroring options.
- `scrcpy` is now a hard package dependency (DEB/RPM) and `instal.sh` installs it automatically when missing.
- Tests for the inline mirroring panel (options toggle, command preview, start/stop, device switching).

### Changed
- Screen mirroring now always opens in a separate scrcpy window; the app no longer forces the X11 Qt platform plugin and no longer needs `xdotool`/`wmctrl`.

### Removed
- In-window scrcpy embedding (`MirrorPage`, `x11_embed.py` and X11 window lookup), which was unreliable on GNOME Wayland.

## [0.5.0] — 2026-12-25

### Added
- Application names in the app list: labels are read from each APK's `AndroidManifest.xml`/`resources.arsc` on the device with a built-in AXML/ARSC parser (no `aapt` needed), loaded in a background worker and cached in `~/.cache/adb-app-manager/labels.json`.
- New package table columns: application name, package name, status icon (enabled/disabled) and type icon (system/user) with tooltips; search matches both application name and package name.
- **Package list…** batch input dialog: paste package names as text, see found/missing packages, mark them in the table or disable/uninstall them directly.
- `AdwaitaComboBox` flat dropdown control used for all selectors (theme, language, filters, bitrates, file roots); Adwaita checkboxes with an SVG check mark; flat Adwaita page headers, toolbars and filter bar.
- Tests for APK label extraction (AXML/ARSC), batch input dialog, new apps table columns/icons/search, hidden checked packages, `AdwaitaComboBox`, X11 preference logic, window lookup and X11 embedding (reparenting, resize tracking, cleanup).

### Fixed
- In-window screen mirroring: the scrcpy window is located by process id and an ASCII-safe title, scrcpy runs with `SDL_VIDEODRIVER=x11`, and the app selects X11/XWayland by default even when `QT_QPA_PLATFORM=wayland` is set globally (override with `ADB_APP_NATIVE_WAYLAND=1`).
- In-window mirroring now really embeds the scrcpy window: on X11/XWayland it is detached from the window manager (`override-redirect`) and reparented into the Qt container's X11 window via libX11 (`core/x11_embed.py`), follows container resizes, and cleans up correctly between sessions.
- Checked packages hidden by a filter stay selected and counted; bulk actions work on them too.
- Package table selection handles filtered views correctly.

### Changed
- Screenshots and documentation updated for the new columns, batch dialog and Adwaita controls.

## [0.4.0] — 2026-12-25

### Added
- File preview and playback in the Files page: double-click or **Preview** downloads the file and opens images, text, audio and video (built-in Qt Multimedia player with an "Open in external application" fallback).
- Collapsible mirroring options block (collapsed by default) to leave room for the mirrored screen.
- Automatic start of in-window mirroring when the Device screen page opens.
- Adwaita-style interface matching current GNOME: flat headerbar, GNOME palettes for light/dark themes, 12 px cards, 8 px controls, GNOME blue accent.

### Changed
- In-window mirroring now works on GNOME Wayland sessions by selecting the X11 platform plugin via XWayland automatically when available, and launching scrcpy with `SDL_VIDEODRIVER=x11` so its window can be embedded with `QWindow.fromWinId`.
- Files page: **Preview** action added; double-click on a file previews it.
- Documentation and screenshots updated for the new mirroring, preview and Adwaita styling.

### Removed
- Floating mirror window mode (button, dialog and scrcpy always-on-top options).

## [0.3.0] — 2026-12-25

### Added
- Device-first navigation: the home screen lists connected devices (model, Android version, USB/Wi-Fi badge) with refresh and a Wi-Fi `adb connect` field; choosing a device opens a hub with **Device screen**, **Applications** and **Files**.
- New file manager for the device: directory browsing (`ls -la` parsing), quick roots, parent navigation, download to PC, upload from PC, create folder, rename and recursive delete, with batch progress and failure reports.
- Screen mirroring page with three modes: embedded inside the main window (X11 embedding via `xdotool`/`wmctrl`), a separate scrcpy window, and a floating window (embedded always-on-top dialog on X11, or an always-on-top borderless scrcpy window elsewhere).
- Theme-aware `QPalette` plus a custom `CheckBoxDelegate`; checkboxes are now visible and readable in both dark and light themes.
- New screenshots in `docs/images/` for the devices screen, device hub, applications, files and mirroring pages.

### Changed
- Main window split into pages with a `QStackedWidget`: `DevicesPage`, `DevicePage`, `AppsPage`, `FilesPage`, `MirrorPage`; global header keeps only theme and language selectors.
- Refresh button in the header replaced with text buttons; Type column widened; application page keeps filters, table, details panel and batch action bar.
- `AdbController` gained `shell_command` (with `shlex.quote` for remote arguments), `run_shell`, `run_raw` and `run_batch`.
- `scrcpy_controller` supports `--always-on-top`, `--window-borderless`, window size options and X11 window lookup.
- UI strings and documentation updated for both languages.

### Removed
- Obsolete `MirrorDialog` and `DeviceSelector` modules (replaced by `MirrorPage` and `DevicesPage`).

## [0.2.0] — 2026-12-25

### Added
- Redesigned main window: header bar with device picker and screen-mirroring button, filter bar, package table with a details panel, and a bottom action bar with selection counters.
- Automatic UI language detection (Russian/English) from the system locale, with a manual override (`Auto / English / Русский`) stored in QSettings.
- Batch processing: checkbox selection in the package table, select-all-visible / clear-selection, header checkbox, Space key toggle, bulk enable, bulk disable and bulk uninstall with progress and a per-item failure report.
- Screen mirroring via scrcpy: USB or Wi-Fi (`adb connect`), screen-off, stay-awake, audio playback, touch display, bitrate and max-size options; device stay-awake settings are saved and restored after the session (based on the author's `scrcpy_usb2-1.sh`).
- Right-hand details panel showing package path, status, type and Universal Android Debloater notes.
- Persisted theme (dark/light) and language preferences.
- Documentation set in English and Russian: `README.md`, `README.ru.md`, `docs/` and `docs/ru/`.
- `tests/` coverage for validators, locale detection, ADB parsers, scrcpy command building, batch worker and offscreen UI smoke tests.
- MIT `LICENSE` and `THIRD_PARTY_NOTICES.md`.

### Changed
- Reworked the UI palette and stylesheet in the style of the author's `camera_recorder` project.
- ADB callbacks are now delivered in the GUI thread via queued signals; batch operations run sequentially in a single worker thread.
- CI workflow updated: Python 3.10–3.13, current GitHub Actions versions, headless Qt tests.
- Packaging scripts updated for version 0.2.0, Python 3.10+ dependency, UAD data placement and scrcpy suggestion.
- Python requirement raised to 3.10+.

### Fixed
- Replaced bare `except:` handlers and duplicated validation logic; the ADB controller now uses shared validators.
- `install_apk` validates the APK path; Wi-Fi addresses are validated for host/port form and port range.
- ADB failures reported with exit code 0 (e.g. `Failure [...]`, `SecurityException`) are now detected.
- Worker threads are cleaned up safely after completion.
- High-DPI attributes are set before creating `QApplication`.
- UAD lists are found both in a source checkout and in an installed package layout.

## [0.1.0] — 2026-05-08

### Added
- Initial modular release: GUI for managing Android applications via ADB.
- View installed applications, enable/disable, uninstall (including system apps).
- Install APK files, export APK files from the device.
- Batch disable dialog.
- Dark/light theme support, Russian and English interface.
- Integration with Universal Android Debloater lists.
- `.deb` and `.rpm` packaging scripts.

### Technical
- Modular architecture with separate UI, core and utils packages.
- Threaded ADB operations, theme system, internationalization support.
