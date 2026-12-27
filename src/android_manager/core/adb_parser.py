"""Pure parsing helpers for ADB command output."""

from typing import Dict, List, Set

from ..utils.constants import SYSTEM_PATHS


def parse_devices(output: str) -> List[str]:
    """Parse ``adb devices`` output and return serials in ``device`` state."""
    devices: List[str] = []
    for line in output.splitlines():
        parts = line.split()
        if len(parts) >= 2 and parts[1] == "device":
            devices.append(parts[0])
    return devices


def parse_packages_with_paths(output: str) -> Dict[str, str]:
    """Parse ``pm list packages -f`` output into ``{package: apk_path}``.

    Lines look like ``package:/data/app/.../base.apk=com.example.app``.
    Malformed lines are skipped.
    """
    packages: Dict[str, str] = {}
    for line in output.splitlines():
        line = line.strip()
        if not line.startswith("package:"):
            continue
        payload = line.removeprefix("package:")
        if "=" not in payload:
            continue
        path, package = payload.rsplit("=", 1)
        package = package.strip()
        if package:
            packages[package] = path.strip()
    return packages


def parse_disabled_packages(output: str) -> Set[str]:
    """Parse ``pm list packages -d`` output into a set of package names."""
    disabled: Set[str] = set()
    for line in output.splitlines():
        line = line.strip()
        if line.startswith("package:"):
            package = line.removeprefix("package:").strip()
            if package:
                disabled.add(package)
    return disabled


def parse_getprop(output: str) -> Dict[str, str]:
    """Parse ``getprop`` output lines like ``[ro.product.model]: [Pixel]``."""
    props: Dict[str, str] = {}
    for line in output.splitlines():
        if "]: [" not in line:
            continue
        key, value = line.split("]: [", 1)
        key = key.strip().lstrip("[")
        value = value.rstrip("]")
        props[key] = value
    return props


def is_system_path(path: str) -> bool:
    """Return True when the APK path belongs to a read-only system partition."""
    return any(part in (path or "") for part in SYSTEM_PATHS)


def is_command_failure(returncode: int, output: str) -> bool:
    """Heuristic for ADB failures that still exit with code 0.

    ``adb shell pm uninstall`` may report ``Failure [...]`` or
    ``Exception occurred ...`` while returning 0.
    """
    if returncode != 0:
        return True
    lowered = (output or "").lower()
    markers = (
        "failure [",
        "error:",
        "exception occurred",
        "security exception",
        "securityexception",
        "permission denied",
        "not allowed",
        "no devices/emulators found",
        "device offline",
        "device unauthorized",
    )
    return any(marker in lowered for marker in markers)
