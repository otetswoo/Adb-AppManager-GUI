"""Tests for Wi-Fi ADB device discovery."""

import socket

import pytest

from src.android_manager.core import device_discovery
from src.android_manager.core.device_discovery import (
    DeviceDiscoveryWorker,
    discover_wifi_devices,
    parse_mdns_services,
    scan_hosts_for_port,
    scan_subnet_for_port,
    subnet_hosts,
)
from src.android_manager.core.adb_controller import AdbController
from src.android_manager.ui.main_window import MainWindow


def test_parse_mdns_services_filters_pairing_and_duplicates():
    output = (
        "List of discovered mdns services\n"
        "adb-R58M123-abcde _adb-tls-connect._tcp 192.168.1.50:37077\n"
        "adb-R58M123-abcde _adb-tls-pairing._tcp 192.168.1.50:37055\n"
        "adb-R58M123-abcde _adb-tls-connect._tcp 192.168.1.50:37077\n"
        "other-service _http._tcp 192.168.1.60:8080\n"
        "phone _adb._tcp 192.168.1.70:5555\n"
        "garbage line without address\n"
    )
    assert parse_mdns_services(output) == [
        "192.168.1.50:37077",
        "192.168.1.70:5555",
    ]


def test_parse_mdns_services_empty_and_unsupported_output():
    assert parse_mdns_services("") == []
    assert parse_mdns_services("List of discovered mdns services\n") == []
    assert parse_mdns_services("mdns: unknown command") == []


def test_subnet_hosts_returns_usable_addresses():
    hosts = subnet_hosts("192.168.1.50")
    assert len(hosts) == 254
    assert hosts[0] == "192.168.1.1"
    assert hosts[-1] == "192.168.1.254"
    assert "192.168.1.50" in hosts


def test_interface_ipv4_prefixes_reads_netmask(monkeypatch):
    import fcntl

    real_ioctl = fcntl.ioctl

    def fake_ioctl(fd, request, arg):
        if request == device_discovery.SIOCGIFADDR:
            return b"\x00" * 20 + socket.inet_aton("10.183.29.196") + b"\x00" * 232
        if request == device_discovery.SIOCGIFNETMASK:
            return b"\x00" * 20 + socket.inet_aton("255.255.252.0") + b"\x00" * 232
        return real_ioctl(fd, request, arg)

    monkeypatch.setattr(
        device_discovery.socket, "if_nameindex", lambda: [(1, "wlp2s0")]
    )
    monkeypatch.setattr(fcntl, "ioctl", fake_ioctl)
    assert device_discovery.interface_ipv4_prefixes() == {"10.183.29.196": 22}


def test_scan_subnet_for_port_scans_interface_subnet(monkeypatch):
    monkeypatch.setattr(
        device_discovery,
        "interface_ipv4_prefixes",
        lambda: {"10.183.29.196": 22},
    )
    probed = []

    def fake_scan(hosts, port=5555, timeout=0.25, max_workers=64,
                  stop_requested=None):
        probed.extend(hosts)
        return [h for h in hosts if h == "10.183.28.42"]

    monkeypatch.setattr(device_discovery, "scan_hosts_for_port", fake_scan)
    found = scan_subnet_for_port(["10.183.29.196"])
    assert found == ["10.183.28.42"]
    assert len(probed) == 1021
    assert "10.183.29.196" not in probed


def test_scan_hosts_for_port_finds_open_port():
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.bind(("127.0.0.1", 0))
    server.listen(1)
    port = server.getsockname()[1]
    try:
        assert scan_hosts_for_port(["127.0.0.1"], port=port, timeout=0.5) == [
            "127.0.0.1"
        ]
    finally:
        server.close()


def test_scan_hosts_for_port_skips_closed_port():
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.bind(("127.0.0.1", 0))
    port = server.getsockname()[1]
    server.close()
    assert scan_hosts_for_port(["127.0.0.1"], port=port, timeout=0.5) == []


def test_discover_wifi_devices_combines_mdns_and_subnet(monkeypatch):
    monkeypatch.setattr(
        device_discovery,
        "query_mdns_services",
        lambda timeout=5.0: (
            "List of discovered mdns services\n"
            "adb-phone _adb-tls-connect._tcp 192.168.1.50:37077\n"
        ),
    )
    monkeypatch.setattr(
        device_discovery,
        "local_ipv4_addresses",
        lambda: ["192.168.1.50"],
    )
    monkeypatch.setattr(
        device_discovery,
        "scan_subnet_for_port",
        lambda addresses, port=5555, timeout=0.25, max_workers=64,
        stop_requested=None: ["192.168.1.20"],
    )
    assert discover_wifi_devices() == [
        "192.168.1.50:37077",
        "192.168.1.20:5555",
    ]


def test_discovery_worker_emits_results(monkeypatch):
    monkeypatch.setattr(
        device_discovery,
        "discover_wifi_devices",
        lambda **kwargs: ["192.168.1.50:5555"],
    )
    worker = DeviceDiscoveryWorker()
    results = []
    worker.discovered.connect(results.append)
    worker.run()
    assert results == [["192.168.1.50:5555"]]


def test_ui_discover_shows_addresses_and_connects(qapp, monkeypatch):
    monkeypatch.setattr(AdbController, "adb_available", staticmethod(lambda: True))
    pending = {}

    def fake_discover(self, callback=None, error_callback=None):
        pending["callback"] = callback
        pending["error"] = error_callback
        return None

    monkeypatch.setattr(AdbController, "discover_wifi_devices", fake_discover)
    monkeypatch.setattr(AdbController, "get_devices", lambda self, *a, **kw: None)
    monkeypatch.setattr(
        AdbController, "get_device_properties", lambda self, *a, **kw: None
    )
    window = MainWindow()
    qapp.processEvents()
    page = window.devices_page

    page._discover_wifi()
    assert pending["callback"] is not None
    assert not page.discover_btn.isEnabled()

    page._on_discovered(["192.168.1.50:37077"])
    assert page.discover_btn.isEnabled()
    assert not page.discovered_frame.isHidden()
    assert page._discovered == ["192.168.1.50:37077"]

    connected = []
    monkeypatch.setattr(
        AdbController,
        "connect_wifi",
        lambda self, address, callback=None, error_callback=None: connected.append(address),
    )
    buttons = [
        page.discovered_layout.itemAt(i).widget()
        for i in range(page.discovered_layout.count())
    ]
    assert [button.text() for button in buttons] == ["192.168.1.50:37077"]
    buttons[0].click()
    assert page.wifi_input.text() == "192.168.1.50:37077"
    assert connected == ["192.168.1.50:37077"]
    window.close()
