#!/bin/bash
set -e

APP_NAME="adb-appmanager-gui"
VERSION="0.9.0"
MAINTAINER="otetswoo"
DESCRIPTION="GUI Android application manager using ADB"

PROJECT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "${PROJECT_DIR}"
RELEASES_DIR="${PROJECT_DIR}/releases"
BUILD_DIR="${PROJECT_DIR}/build/deb"
DEB_DIR="${BUILD_DIR}/${APP_NAME}_${VERSION}"
INSTALL_DIR="${DEB_DIR}/opt/${APP_NAME}"
DEBIAN_DIR="${DEB_DIR}/DEBIAN"

echo "Building ${APP_NAME} .deb package..."

# Clean and create directories
rm -rf "${BUILD_DIR}"
mkdir -p "${INSTALL_DIR}" "${DEBIAN_DIR}" "${RELEASES_DIR}"
mkdir -p "${DEB_DIR}/usr/bin"
mkdir -p "${DEB_DIR}/usr/share/applications"
mkdir -p "${DEB_DIR}/usr/share/icons/hicolor/256x256/apps"

# Copy source code
echo "Copying source files..."
cp -r src/* "${INSTALL_DIR}/"
cp requirements.txt "${INSTALL_DIR}/" 2>/dev/null || true
cp README.md "${INSTALL_DIR}/" 2>/dev/null || true
cp LICENSE "${INSTALL_DIR}/" 2>/dev/null || true
find "${INSTALL_DIR}" -type d -name "__pycache__" -prune -exec rm -rf {} + 2>/dev/null || true
find "${INSTALL_DIR}" -type f -name "*.pyc" -delete 2>/dev/null || true

# Copy data files
if [ -f "uad_lists.json" ]; then
    cp uad_lists.json "${INSTALL_DIR}/uad_lists.json"
fi

# Copy icon files from icons directory (all hicolor sizes)
for size in 16 32 48 64 128 256 512; do
    icon="src/android_manager/ui/icons/icon-${size}.png"
    if [ -f "${icon}" ]; then
        if [ "${size}" = "256" ]; then
            cp "${icon}" "${INSTALL_DIR}/"
        fi
        mkdir -p "${DEB_DIR}/usr/share/icons/hicolor/${size}x${size}/apps"
        cp "${icon}" "${DEB_DIR}/usr/share/icons/hicolor/${size}x${size}/apps/adb-app-manager.png"
    fi
done

# Create launcher
cat > "${INSTALL_DIR}/run.sh" << 'EOF'
#!/bin/bash
cd /opt/adb-appmanager-gui
exec python3 -m android_manager.main "$@"
EOF
chmod +x "${INSTALL_DIR}/run.sh"

# Create system symlink
ln -s "/opt/${APP_NAME}/run.sh" "${DEB_DIR}/usr/bin/adb-appmanager"

# Copy desktop file
if [ -f "scripts/adb-app-manager.desktop" ]; then
    cp scripts/adb-app-manager.desktop "${DEB_DIR}/usr/share/applications/"
fi

# Create control file
cat > "${DEBIAN_DIR}/control" << EOF
Package: ${APP_NAME}
Version: ${VERSION}
Section: admin
Priority: optional
Architecture: all
Depends: python3 (>= 3.10), python3-pip, python3-pyqt5, adb, scrcpy
Maintainer: ${MAINTAINER}
Description: ${DESCRIPTION}
 Adb AppManager GUI provides a graphical interface to manage
 Android applications using ADB. Features include:
 .
  * View, search and filter installed applications
  * Enable/disable/uninstall applications individually or in batches
  * Install and export APK files
  * Screen mirroring via scrcpy over USB or Wi-Fi
  * Automatic RU/EN locale detection, dark/light themes
  * Universal Android Debloater descriptions
Homepage: https://github.com/otetswoo/Adb-AppManager-GUI
EOF

# Create postinst
cat > "${DEBIAN_DIR}/postinst" << 'EOF'
#!/bin/bash
set -e
if [ -f /opt/adb-appmanager-gui/requirements.txt ]; then
    pip3 install -r /opt/adb-appmanager-gui/requirements.txt || true
fi
if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database /usr/share/applications || true
fi
if [ -d /usr/share/icons/hicolor ]; then
    if command -v gtk-update-icon-cache >/dev/null 2>&1; then
        gtk-update-icon-cache -f -t /usr/share/icons/hicolor >/dev/null 2>&1 || true
    fi
    if command -v gtk4-update-icon-cache >/dev/null 2>&1; then
        gtk4-update-icon-cache -f -t /usr/share/icons/hicolor >/dev/null 2>&1 || true
    fi
fi
exit 0
EOF
chmod +x "${DEBIAN_DIR}/postinst"

# Build
DEB_FILE="${RELEASES_DIR}/${APP_NAME}_${VERSION}_all.deb"
dpkg-deb --build "${DEB_DIR}" "${DEB_FILE}"

echo "✅ Package created: releases/${APP_NAME}_${VERSION}_all.deb"
ls -lh "${RELEASES_DIR}"/*.deb
