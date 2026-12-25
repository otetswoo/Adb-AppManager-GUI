"""Tests for ADB output parsers and package list assembly."""

from src.android_manager.core.adb_parser import (
    is_command_failure,
    is_system_path,
    parse_devices,
    parse_disabled_packages,
    parse_getprop,
    parse_packages_with_paths,
)
from src.android_manager.core.adb_controller import build_package_list
from src.android_manager.utils.constants import (
    STATUS_DISABLED,
    STATUS_ENABLED,
    TYPE_SYSTEM,
    TYPE_USER,
)


def test_parse_devices():
    output = (
        "List of devices attached\n"
        "emulator-5554\tdevice\n"
        "R58M123\tunauthorized\n"
        "192.168.1.50:5555\tdevice\n"
        "\n"
    )
    assert parse_devices(output) == ["emulator-5554", "192.168.1.50:5555"]


def test_parse_packages_with_paths():
    output = (
        "package:/data/app/~~abc/com.example.app-1/base.apk=com.example.app\n"
        "package:/system/product/app/Chrome/Chrome.apk=com.android.chrome\n"
        "garbage line\n"
        "package:/data/app/no_equals.apk\n"
    )
    parsed = parse_packages_with_paths(output)
    assert parsed["com.example.app"].endswith("base.apk")
    assert parsed["com.android.chrome"].startswith("/system/")
    assert len(parsed) == 2


def test_parse_disabled_packages():
    output = "package:com.example.one\npackage:com.example.two\n"
    assert parse_disabled_packages(output) == {"com.example.one", "com.example.two"}


def test_parse_getprop():
    output = (
        "[ro.product.brand]: [Google]\n"
        "[ro.product.model]: [Pixel 7]\n"
        "[ro.build.version.release]: [14]\n"
        "[malformed line]\n"
    )
    props = parse_getprop(output)
    assert props["ro.product.brand"] == "Google"
    assert props["ro.product.model"] == "Pixel 7"
    assert props["ro.build.version.release"] == "14"
    assert len(props) == 3


def test_is_system_path():
    assert is_system_path("/system/app/Settings/Settings.apk")
    assert is_system_path("/product/priv-app/Launcher/Launcher.apk")
    assert is_system_path("/apex/com.android.runtime/base.apk")
    assert not is_system_path("/data/app/~~abc/com.example/base.apk")


def test_is_command_failure():
    assert is_command_failure(1, "")
    assert is_command_failure(0, "Failure [DELETE_FAILED_INTERNAL_ERROR]")
    assert is_command_failure(0, "Error: device offline")
    assert is_command_failure(0, "java.lang.SecurityException: ...")
    assert not is_command_failure(0, "Success")
    assert not is_command_failure(0, "")


def test_build_package_list():
    packages_out = (
        "package:/data/app/~~1/com.example.app-1/base.apk=com.example.app\n"
        "package:/system/app/Settings/Settings.apk=com.android.settings\n"
    )
    disabled_out = "package:com.example.app\n"
    result = build_package_list(packages_out, disabled_out)
    by_name = {item.package: item for item in result}

    assert [item.package for item in result] == ["com.android.settings", "com.example.app"]
    assert by_name["com.example.app"].status == STATUS_DISABLED
    assert by_name["com.example.app"].app_type == TYPE_USER
    assert by_name["com.android.settings"].status == STATUS_ENABLED
    assert by_name["com.android.settings"].app_type == TYPE_SYSTEM
