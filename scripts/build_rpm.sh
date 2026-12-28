#!/bin/bash
set -e

APP_NAME="adb-appmanager-gui"
VERSION="0.9.2"
RELEASE="1"

PROJECT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "${PROJECT_DIR}"
RELEASES_DIR="${PROJECT_DIR}/releases"
BUILD_DIR="${PROJECT_DIR}/build/rpm"
RPM_BUILD_DIR="${BUILD_DIR}/rpmbuild"
STAGE_DIR="${RPM_BUILD_DIR}/SOURCES/${APP_NAME}-${VERSION}"

echo "Building ${APP_NAME} .rpm package..."

# Clean and create directories
rm -rf "${BUILD_DIR}"
mkdir -p "${RPM_BUILD_DIR}"/{BUILD,RPMS,SOURCES,SPECS,SRPMS}
mkdir -p "${STAGE_DIR}" "${RELEASES_DIR}"

# Stage source files for rpmbuild
echo "Staging source files..."
cp -r src "${STAGE_DIR}/src"
cp requirements.txt "${STAGE_DIR}/" 2>/dev/null || true
cp README.md "${STAGE_DIR}/" 2>/dev/null || true
cp LICENSE "${STAGE_DIR}/" 2>/dev/null || true
if [ -f "uad_lists.json" ]; then
    cp uad_lists.json "${STAGE_DIR}/"
fi
for size in 16 32 48 64 128 256 512; do
    icon="src/android_manager/ui/icons/icon-${size}.png"
    if [ -f "${icon}" ]; then
        cp "${icon}" "${STAGE_DIR}/icon-${size}.png"
    fi
done
if [ -f "scripts/adb-app-manager.desktop" ]; then
    cp scripts/adb-app-manager.desktop "${STAGE_DIR}/adb-app-manager.desktop"
fi
find "${STAGE_DIR}" -type d -name "__pycache__" -prune -exec rm -rf {} + 2>/dev/null || true
find "${STAGE_DIR}" -type f -name "*.pyc" -delete 2>/dev/null || true

# Create launcher
cat > "${STAGE_DIR}/run.sh" << 'EOF'
#!/bin/bash
cd /opt/adb-appmanager-gui
exec python3 -m android_manager.main "$@"
EOF
chmod +x "${STAGE_DIR}/run.sh"

# Create spec file
cat > "${RPM_BUILD_DIR}/SPECS/${APP_NAME}.spec" << EOF
Name:           ${APP_NAME}
Version:        ${VERSION}
Release:        ${RELEASE}%{?dist}
Summary:        GUI Android application manager
Group:          Applications/System

License:        MIT
URL:            https://github.com/otetswoo/Adb-AppManager-GUI

BuildArch:      noarch
AutoReqProv:    no
Requires:       python3 >= 3.10
Requires:       android-tools
Requires:       scrcpy

%description
Adb AppManager GUI provides a graphical interface to manage
Android applications using ADB. Features include:
- View, search and filter installed applications
- Enable/disable/uninstall applications individually or in batches
- Install and export APK files
- Screen mirroring via scrcpy over USB or Wi-Fi
- Automatic RU/EN locale detection, dark/light themes
- Universal Android Debloater descriptions

%install
rm -rf %{buildroot}
mkdir -p %{buildroot}/opt/${APP_NAME}
cp -a %{_sourcedir}/${APP_NAME}-${VERSION}/src/. %{buildroot}/opt/${APP_NAME}/
cp %{_sourcedir}/${APP_NAME}-${VERSION}/requirements.txt %{buildroot}/opt/${APP_NAME}/
cp %{_sourcedir}/${APP_NAME}-${VERSION}/README.md %{buildroot}/opt/${APP_NAME}/ 2>/dev/null || true
cp %{_sourcedir}/${APP_NAME}-${VERSION}/LICENSE %{buildroot}/opt/${APP_NAME}/ 2>/dev/null || true
cp %{_sourcedir}/${APP_NAME}-${VERSION}/uad_lists.json %{buildroot}/opt/${APP_NAME}/ 2>/dev/null || true
cp %{_sourcedir}/${APP_NAME}-${VERSION}/icon-256.png %{buildroot}/opt/${APP_NAME}/
cp %{_sourcedir}/${APP_NAME}-${VERSION}/run.sh %{buildroot}/opt/${APP_NAME}/run.sh
chmod 755 %{buildroot}/opt/${APP_NAME}/run.sh
mkdir -p %{buildroot}/usr/bin
ln -s /opt/${APP_NAME}/run.sh %{buildroot}/usr/bin/adb-appmanager
mkdir -p %{buildroot}/usr/share/applications
cp %{_sourcedir}/${APP_NAME}-${VERSION}/adb-app-manager.desktop %{buildroot}/usr/share/applications/
for size in 16 32 48 64 128 256 512; do
    if [ -f %{_sourcedir}/${APP_NAME}-${VERSION}/icon-\${size}.png ]; then
        mkdir -p %{buildroot}/usr/share/icons/hicolor/\${size}x\${size}/apps
        cp %{_sourcedir}/${APP_NAME}-${VERSION}/icon-\${size}.png %{buildroot}/usr/share/icons/hicolor/\${size}x\${size}/apps/adb-app-manager.png
    fi
done

%post
if [ -f /opt/${APP_NAME}/requirements.txt ]; then
    if command -v pip3 >/dev/null 2>&1; then
        pip3 install -r /opt/${APP_NAME}/requirements.txt || true
    fi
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

%files
/opt/${APP_NAME}/
/usr/bin/adb-appmanager
/usr/share/applications/adb-app-manager.desktop
/usr/share/icons/hicolor/

%changelog
* $(LC_ALL=C date +"%a %b %d %Y") otetswoo - ${VERSION}-${RELEASE}
- Initial package release
EOF

# Build RPM
rpmbuild -bb --define "_topdir ${RPM_BUILD_DIR}" "${RPM_BUILD_DIR}/SPECS/${APP_NAME}.spec"

# Copy result
cp "${RPM_BUILD_DIR}/RPMS/noarch/"*.rpm "${RELEASES_DIR}/" 2>/dev/null || \
cp "${RPM_BUILD_DIR}/RPMS/x86_64/"*.rpm "${RELEASES_DIR}/" 2>/dev/null || true

echo "✅ Package created:"
ls -lh "${RELEASES_DIR}"/*.rpm 2>/dev/null || echo "⚠ RPM build may have failed, check output above"
