# Known limitations and troubleshooting

## Device is not shown in the list

- Check that `adb devices` in a terminal lists it as `device`, not `unauthorized` or `offline`.
- For `unauthorized`, confirm the authorization prompt on the phone screen; if it does not appear, revoke USB debugging authorizations in Developer options and reconnect.
- For `offline`, replug the cable or run `adb kill-server && adb start-server`.
- Wireless devices can be connected manually with `adb connect host:port` (or through the mirroring dialog) or found with **Find in network** on the Devices screen (mDNS and a scan of the local subnet on port `5555`).

## "ADB not found"

Install Android platform tools: `sudo apt-get install android-tools` on ALT Linux, `sudo apt install adb` on Debian/Ubuntu. The application shows this message instead of failing silently when `adb` is missing from `PATH`.

## Screen mirroring does not start

- The **Show** button is disabled and a warning is shown when `scrcpy` is not installed. Packages and `instal.sh` install `scrcpy` automatically; when running from source install the `scrcpy` package.
- scrcpy and the application must see the same device. If the device was connected in another terminal with a different `adb` binary, it may not appear; restart the application.
- With Wi-Fi mirroring the dialog runs `adb connect` and adds the device; if the connection fails, check that USB debugging or wireless debugging is enabled and the `host:port` address is correct.
- If mirroring over USB ends unexpectedly, reconnect the cable; the application restores the saved stay-awake settings when the scrcpy process exits.

## Packages cannot be disabled or uninstalled

- System packages may be protected by the vendor: `pm` returns a `Security exception` or `not allowed`. Such a package cannot be changed without root or vendor tools.
- Uninstalling a package removes it only for the current Android user (`--user 0`); it does not physically modify read-only system partitions.
- Batch results are listed in a dialog after the operation; packages that failed keep their error text.

## Files page shows an error or an empty list

- The Files page runs `ls -la` through `adb shell`. If the directory is not readable for the shell user, the status bar shows the ADB error text.
- Paths are quoted before being sent to the device; names with spaces are supported. Switching to `/sdcard` is the safest starting point on modern Android.
- Uploads and downloads write into the current device directory and the chosen local directory; check free space if a batch fails for every item.

## Preview does not play audio or video

- Preview downloads the file to a temporary folder first; opening very large files over USB takes time.
- Audio and video use PyQt5 QtMultimedia (GStreamer on Linux). If a codec is missing, the dialog reports that the built-in player could not open the file — press **Open in external application**. The external button is always available even when the built-in player works.
- Text preview shows at most the first 512 KB of a file; images are scaled to fit the dialog.

## Application names are not shown

- Labels are read from APK files on the device with the built-in manifest/resources parser; on-device `unzip` is preferred and a partial `dd` read is used as a fallback. If neither works for a package, the name is derived from the package name.
- Resolved labels are cached in `~/.cache/adb-app-manager/labels.json`; delete this file to force reloading. Labels load in the background — the status bar shows progress.

## Webcam does not appear in a virtual camera

- Check that the installed scrcpy supports `--v4l2-sink`: `scrcpy --help | grep v4l2`. If the option is missing, install a newer scrcpy build.
- Load the v4l2loopback module: `sudo modprobe v4l2loopback exclusive_caps=1 video_nr=2 card_label="Android Camera"`. After loading, `/dev/video2` (or another number) should appear — enter it in the **Device** field of the **Webcam** panel.
- If the `v4l2loopback` package is missing, install it for the running kernel; with Secure Boot enabled the module may need to be signed.
- Camera preview and file recording work without v4l2loopback. Device audio capture usually requires Android 11+; if it fails, scrcpy continues with video only.

## UAD descriptions are missing

`uad_lists.json` may not be found, or the package may be absent from the list. Press **Update UAD database** on the Applications page to download the latest list from its upstream source (an Internet connection is required). The loader checks `~/.local/share/android-manager/uad_lists.json`, the module directory, the package root, the repository root and `data/` in the working directory. See [building.md](building.md#data-files) for details.

## Settings look wrong after an update

Language and theme are stored in `~/.config/otetswoo/adb-app-manager.conf`. Delete this file (or set the language selector back to `Auto`) to reset them to defaults.

## Headless test failures

UI tests need the offscreen platform plugin:

```sh
QT_QPA_PLATFORM=offscreen python3 -m pytest tests/ -v
```

On minimal systems the Qt XCB plugin may need extra packages (`libxcb-xinerama0`, `libxkbcommon-x11-0`, `libegl1`), as installed in the CI workflow.
