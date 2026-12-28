# Requirements, building, tests

## Supported platform

- Linux desktop (X11 or Wayland).
- Python 3.10+.
- Runtime dependencies: PyQt5 ≥ 5.15, `adb`, `scrcpy` (screen mirroring; installed as a package dependency).
- No other Python packages are needed at runtime.

## Development environment

```sh
git clone https://github.com/otetswoo/Adb-AppManager-GUI.git
cd Adb-AppManager-GUI
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
```

`requirements-dev.txt` includes PyQt5, pytest, pytest-qt, flake8, black and mypy.

## Running the application

```sh
python3 main.py
```

The entry point adds `src/` to `sys.path` and calls `android_manager.main.main()`. Inside an installation the module can also be started with `python3 -m android_manager.main`.

## Tests and checks

```sh
QT_QPA_PLATFORM=offscreen python3 -m pytest tests/ -v
flake8 src/ --max-line-length=100
black --check src/
```

UI tests run headless with the Qt `offscreen` platform plugin and use demo data, so neither a device nor `adb` is required. The test suite covers:

- package name, APK path, device ID and Wi-Fi address validation;
- Russian/English locale detection and explicit language overrides;
- ADB output parsers (`devices`, `pm list packages`, `getprop`, failure detection);
- scrcpy command building and batch worker behaviour;
- file manager helpers: `ls -la` parsing, path helpers, name validation, safe shell quoting;
- file preview helpers (`detect_preview_kind`, text truncation), preview dialog and FilesPage preview flow;
- APK label extraction (AXML manifest, `resources.arsc` resolution, friendly-name fallback, cache keys);
- package table columns/icons/search, hidden checked packages and the batch package list dialog;
- Adwaita dropdown painting;
- inline Device screen panel: options toggle, scrcpy command preview, start/stop with a fake session and device switching;
- offscreen UI smoke tests: device cards, hub navigation, multi-selection, filters, language switch, details panel and files page navigation.

## Building packages

The scripts in `scripts/` build packages from the working tree.

### DEB

Requirements: `dpkg-deb`. Run:

```sh
bash scripts/build_deb.sh
```

Result: `releases/adb-appmanager-gui_0.9.1_all.deb`. Final packages are written to `releases/`, intermediate build files to `build/`. The application is installed to `/opt/adb-appmanager-gui`, with `/usr/bin/adb-appmanager`, a desktop entry and a 256×256 icon.

### RPM

Requirements: `rpmbuild`. Run:

```sh
bash scripts/build_rpm.sh
```

Result: `releases/adb-appmanager-gui-0.9.1-1.noarch.rpm`.

### Both

```sh
bash scripts/build_all.sh
```

The script checks for `python3`, `dpkg-deb` and `rpmbuild`, then runs both builds.

## CI

`.github/workflows/python-tests.yml` runs on pushes and pull requests for Python 3.10–3.13: installs dependencies, runs pytest with `QT_QPA_PLATFORM=offscreen`, runs flake8 and `black --check`.

## Data files

`uad_lists.json` lives in the repository root. The **Update UAD database** button on the Applications page downloads the latest list from the UAD upstream source and saves it to `~/.local/share/android-manager/uad_lists.json` (or `$XDG_DATA_HOME/android-manager/uad_lists.json`) without replacing the bundled file. `UADLoader` checks the user copy first, then next to its module, in the package root (installed layout), in the repository root and in `data/` relative to the working directory. If the downloaded file is invalid, the previous database stays in use.
