"""Validation utilities"""

import re
from typing import Optional

PACKAGE_NAME_RE = re.compile(r"^[a-zA-Z][\w.\-]*$")
DEVICE_ID_RE = re.compile(r"[^\w.\-:]")
WIFI_ADDRESS_RE = re.compile(r"^[0-9a-zA-Z.\-]+:\d{1,5}$")
APK_PATH_RE = re.compile(r"\.apk$", re.IGNORECASE)


def validate_package_name(package: str) -> bool:
    """Validate an Android package name.

    Accepts dotted names such as ``com.example.app`` and rejects empty strings,
    names starting with a digit and strings with spaces or shell metacharacters.
    """
    return bool(package) and bool(PACKAGE_NAME_RE.match(package))


def validate_apk_path(path: str) -> bool:
    """Return True if the path points to an .apk file."""
    return bool(path) and bool(APK_PATH_RE.search(path))


def sanitize_device_id(device_id: str) -> Optional[str]:
    """Remove characters that are not valid in an ADB serial number."""
    if not device_id:
        return None
    cleaned = DEVICE_ID_RE.sub("", device_id)
    return cleaned or None


def validate_wifi_address(address: str) -> bool:
    """Validate a Wi-Fi ADB address in ``host:port`` form."""
    if not address or not WIFI_ADDRESS_RE.match(address.strip()):
        return False
    port = address.strip().rsplit(":", 1)[1]
    return 1 <= int(port) <= 65535


def is_wireless_serial(serial: str) -> bool:
    """Wi-Fi ADB serials look like ``host:port``."""
    return ":" in (serial or "")
