"""Tests for validation utilities."""

from src.android_manager.utils.validators import (
    sanitize_device_id,
    validate_apk_path,
    validate_package_name,
    validate_wifi_address,
)


def test_validate_package_name():
    assert validate_package_name("com.example.app")
    assert validate_package_name("org.mozilla.firefox")
    assert validate_package_name("com.android.chrome")
    assert validate_package_name("com.vendor-app.tool")

    assert not validate_package_name("")
    assert not validate_package_name(None)
    assert not validate_package_name("123invalid")
    assert not validate_package_name("invalid;package")
    assert not validate_package_name("invalid package")
    assert not validate_package_name("com.example;rm -rf /")


def test_validate_apk_path():
    assert validate_apk_path("/path/to/app.apk")
    assert validate_apk_path("C:\\Users\\test\\app.apk")
    assert validate_apk_path("/path/to/APP.APK")
    assert not validate_apk_path("/path/to/file.txt")
    assert not validate_apk_path("")
    assert not validate_apk_path(None)


def test_sanitize_device_id():
    assert sanitize_device_id("emulator-5554") == "emulator-5554"
    assert sanitize_device_id("192.168.1.100:5555") == "192.168.1.100:5555"
    assert sanitize_device_id("invalid;device") == "invaliddevice"
    assert sanitize_device_id("") is None


def test_validate_wifi_address():
    assert validate_wifi_address("192.168.1.50:5555")
    assert validate_wifi_address("phone.local:5555")
    assert not validate_wifi_address("192.168.1.50")
    assert not validate_wifi_address("192.168.1.50:99999")
    assert not validate_wifi_address("192.168.1.50:5555; id")
    assert not validate_wifi_address("")
