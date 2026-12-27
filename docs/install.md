# Install, update, remove

## Requirements

- Linux desktop (X11 or Wayland session);
- Python 3.10+ with PyQt5;
- `adb` (Android platform tools): `android-tools` on ALT Linux, `adb` on Debian/Ubuntu;
- `scrcpy` for screen mirroring: packages and `instal.sh` install it automatically; when running from source, install it separately.

On the Android device enable **Settings → About phone → tap Build number 7 times**, then **Developer options → USB debugging**. Connect the device with a USB cable and confirm the authorization prompt on its screen.

## One-command install and update

`instal.sh` downloads the matching package from the latest GitHub release, installs or updates Android App Manager and refreshes the icon caches.

Install or update:

```sh
curl -fsSL https://raw.githubusercontent.com/otetswoo/Adb-AppManager-GUI/main/instal.sh | bash
```

The script detects the distribution and package manager (DEB or RPM), picks the asset for the host architecture, installs `scrcpy` automatically if it is missing, installs the application package with the system package manager (asking for `sudo` only for installation), and then:

- removes stale user icon caches (`~/.cache/icon-cache.kcache`, GTK 3/4 icon caches);
- regenerates the system and user `hicolor` icon theme caches (`gtk-update-icon-cache`, `gtk4-update-icon-cache`, `xdg-icon-resource`);
- updates the desktop application database and, when present, the KDE menu cache (`kbuildsycoca`) and XFCE desktop icons.

Options:

```sh
curl -fsSL https://raw.githubusercontent.com/otetswoo/Adb-AppManager-GUI/main/instal.sh | bash -s -- --dry-run
curl -fsSL https://raw.githubusercontent.com/otetswoo/Adb-AppManager-GUI/main/instal.sh | bash -s -- --help
```

If the icon in the application menu is still stale after installation, log out and log back in.

## Run from source

```sh
git clone https://github.com/otetswoo/Adb-AppManager-GUI.git
cd Adb-AppManager-GUI
python3 -m pip install --user -r requirements.txt
python3 main.py
```

A virtual environment is a cleaner alternative:

```sh
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python main.py
```

## DEB and RPM packages

The repository contains build scripts (they assemble packages from the current working tree):

```sh
bash scripts/build_all.sh
```

This produces `releases/adb-appmanager-gui_0.9.0_all.deb` and `releases/adb-appmanager-gui-0.9.0-1.noarch.rpm`. Build requirements and individual script usage are in [building.md](building.md).

Install on Debian/Ubuntu:

```sh
sudo apt install ./releases/adb-appmanager-gui_0.9.0_all.deb
```

Install on ALT Linux:

```sh
sudo apt-get install -y -- "$(realpath releases/adb-appmanager-gui-0.9.0-1.noarch.rpm)"
```

The scripts install the application into `/opt/adb-appmanager-gui`, add the `adb-appmanager` launcher, a desktop entry and a 256×256 icon. The package asks `pip3` to install PyQt5 at post-install time if it is missing; on distributions with a system PyQt5 package installing it beforehand avoids network access during installation.

## Update

- For a source checkout: `git pull` and restart the application.
- For packages: rebuild and install the new package the same way as above; the old files in `/opt/adb-appmanager-gui` are replaced by the package manager.

Settings (language and theme) are kept in `~/.config/otetswoo/adb-app-manager.conf` and survive updates and removal.

## Remove

```sh
# Debian / Ubuntu
sudo apt remove adb-appmanager-gui

# ALT Linux
sudo apt-get remove adb-appmanager-gui
```

The package scripts install PyQt5 through `pip3` if it was missing; if it was installed that way, remove it manually (`pip3 uninstall PyQt5`) or leave it for other Qt applications.
