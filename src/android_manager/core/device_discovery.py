"""Discover Android devices available for ADB over Wi-Fi."""

import ipaddress
import shutil
import socket
import struct
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from typing import Callable, Dict, List, Optional, Sequence, Set

from PyQt5.QtCore import QThread, pyqtSignal

from ..utils.constants import DEFAULT_WIFI_PORT
from ..utils.validators import validate_wifi_address

MDNS_HEADER = "list of discovered mdns services"
SCAN_PREFIX = 24
SIOCGIFADDR = 0x8915
SIOCGIFNETMASK = 0x891B


def _is_lan_ipv4(address: str) -> bool:
    """Return True for a usable IPv4 address of a local interface."""
    try:
        ip = ipaddress.ip_address(address)
    except ValueError:
        return False
    if ip.version != 4:
        return False
    return not (
        ip.is_loopback or ip.is_link_local or ip.is_multicast or ip.is_unspecified
    )


def local_ipv4_addresses() -> List[str]:
    """Return IPv4 addresses of local network interfaces that may host devices."""
    addresses: Set[str] = set()
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ip = info[4][0]
            if _is_lan_ipv4(ip):
                addresses.add(ip)
    except OSError:
        pass

    # A UDP connect sends no packets but selects the interface from the routing table.
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.connect(("192.0.2.1", 9))
        ip = sock.getsockname()[0]
        if _is_lan_ipv4(ip):
            addresses.add(ip)
    except OSError:
        pass
    finally:
        sock.close()
    return sorted(addresses)


def interface_ipv4_prefixes() -> Dict[str, int]:
    """Return ``address -> prefix length`` for local IPv4 interfaces."""
    prefixes: Dict[str, int] = {}
    try:
        import fcntl
    except ImportError:  # pragma: no cover - non-POSIX platforms
        return prefixes
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        for _, name in socket.if_nameindex():
            request = struct.pack("256s", name.encode("utf-8")[:15])
            try:
                address = socket.inet_ntoa(
                    fcntl.ioctl(sock.fileno(), SIOCGIFADDR, request)[20:24]
                )
                netmask = socket.inet_ntoa(
                    fcntl.ioctl(sock.fileno(), SIOCGIFNETMASK, request)[20:24]
                )
            except OSError:
                continue
            if not _is_lan_ipv4(address):
                continue
            try:
                network = ipaddress.ip_network(f"{address}/{netmask}", strict=False)
            except ValueError:
                continue
            prefixes[address] = network.prefixlen
    except OSError:  # pragma: no cover - defensive
        pass
    finally:
        sock.close()
    return prefixes


def subnet_hosts(address: str, prefix: int = SCAN_PREFIX) -> List[str]:
    """Return host addresses of the IPv4 subnet containing ``address``."""
    network = ipaddress.ip_network(f"{address}/{prefix}", strict=False)
    return [str(host) for host in network.hosts()]


@dataclass(frozen=True)
class DiscoveredDevice:
    """Device address found on the local network and its display name."""

    address: str
    name: str = ""


def parse_mdns_devices(output: str) -> List[DiscoveredDevice]:
    """Parse ``adb mdns services`` output into address + service name entries.

    Wireless debugging on Android 11+ advertises an ``_adb-tls-connect._tcp``
    service; the pairing service is skipped because it accepts only the pairing
    code. Additional third-party ``_adb._tcp`` services are accepted too.
    """
    devices: List[DiscoveredDevice] = []
    seen: Set[str] = set()
    for raw_line in (output or "").splitlines():
        line = raw_line.strip()
        if not line or line.lower().startswith(MDNS_HEADER):
            continue
        tokens = line.split()
        address = None
        service = None
        name = ""
        for token in tokens:
            if validate_wifi_address(token):
                address = token
            elif token.startswith("_"):
                service = token
            elif not name:
                name = token
        if not address or address in seen:
            continue
        lowered_service = (service or "").lower()
        if service is not None:
            if "pairing" in lowered_service or "_adb" not in lowered_service:
                continue
        elif "pairing" in line.lower():
            continue
        seen.add(address)
        devices.append(DiscoveredDevice(address=address, name=name))
    return devices


def parse_mdns_services(output: str) -> List[str]:
    """Extract connect addresses from ``adb mdns services`` output."""
    return [device.address for device in parse_mdns_devices(output)]


def query_mdns_services(
    timeout: float = 5.0,
    stop_requested: Optional[Callable[[], bool]] = None,
) -> str:
    """Run ``adb mdns services`` and return its combined output.

    Returns an empty string when ADB is unavailable, the command failed or
    this ADB version does not support the ``mdns`` subcommand.
    """
    adb = shutil.which("adb")
    if not adb:
        return ""
    try:
        process = subprocess.Popen(
            [adb, "mdns", "services"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
    except OSError:
        return ""
    deadline = time.monotonic() + timeout
    try:
        while process.poll() is None:
            if stop_requested is not None and stop_requested():
                process.kill()
                break
            if time.monotonic() >= deadline:
                process.kill()
                break
            time.sleep(0.05)
        stdout, stderr = process.communicate(timeout=1)
    except Exception:
        try:
            process.kill()
            process.communicate(timeout=1)
        except Exception:
            pass
        return ""
    return (stdout or "") + (stderr or "")


def _run_adb(args: Sequence[str], timeout: float = 4.0) -> str:
    adb = shutil.which("adb")
    if not adb:
        return ""
    try:
        result = subprocess.run(
            [adb, *args],
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return ((result.stdout or "") + (result.stderr or "")).strip()


def _clean_getprop(output: str) -> str:
    line = output.strip().splitlines()[0] if output.strip() else ""
    lowered = line.lower()
    if not line or "error" in lowered or "not found" in lowered:
        return ""
    return line


def _format_device_name(brand: str, model: str) -> str:
    brand = (brand or "").strip()
    model = (model or "").strip()
    if brand and model and brand.lower() not in model.lower():
        return f"{brand} {model}"
    return model or brand


def _read_adb_device_name(address: str) -> str:
    model = _clean_getprop(
        _run_adb(["-s", address, "shell", "getprop", "ro.product.model"], timeout=3)
    )
    if not model:
        return ""
    brand = _clean_getprop(
        _run_adb(
            ["-s", address, "shell", "getprop", "ro.product.manufacturer"],
            timeout=2,
        )
    )
    return _format_device_name(brand, model)


def _connected_adb_serials() -> Set[str]:
    output = _run_adb(["devices"], timeout=4)
    serials: Set[str] = set()
    for line in output.splitlines()[1:]:
        parts = line.split()
        if len(parts) >= 2 and parts[1] == "device":
            serials.add(parts[0])
    return serials


def resolve_device_names(
    devices: Sequence[DiscoveredDevice],
    stop_requested: Optional[Callable[[], bool]] = None,
) -> List[DiscoveredDevice]:
    """Ask ADB for model names of discovered devices.

    A device that is not connected yet is connected only for the lookup and
    disconnected again, so discovery does not change connectivity state.
    """
    if not devices:
        return []
    connected = _connected_adb_serials()
    resolved: List[DiscoveredDevice] = []
    for index, device in enumerate(devices):
        if stop_requested is not None and stop_requested():
            resolved.extend(devices[index:])
            break
        was_connected = device.address in connected
        name = ""
        if not was_connected:
            output = _run_adb(["connect", device.address], timeout=4)
            lowered = output.lower()
            if "connected to" not in lowered and "already connected" not in lowered:
                output = ""
        if was_connected or output:
            name = _read_adb_device_name(device.address)
        if not was_connected and output:
            _run_adb(["disconnect", device.address], timeout=3)
        resolved.append(
            DiscoveredDevice(
                address=device.address,
                name=name or device.name,
            )
        )
    return resolved


def _probe_host(host: str, port: int, timeout: float) -> bool:
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.settimeout(timeout)
    try:
        return sock.connect_ex((host, port)) == 0
    except OSError:
        return False
    finally:
        sock.close()


def scan_hosts_for_port(
    hosts: Sequence[str],
    port: int = DEFAULT_WIFI_PORT,
    timeout: float = 0.25,
    max_workers: int = 64,
    stop_requested: Optional[Callable[[], bool]] = None,
) -> List[str]:
    """Return hosts from ``hosts`` that accept TCP connections on ``port``."""
    candidates = list(hosts)
    if not candidates:
        return []
    found: Set[str] = set()
    pool = ThreadPoolExecutor(max_workers=min(max_workers, len(candidates)))
    try:
        futures = {
            pool.submit(_probe_host, host, port, timeout): host for host in candidates
        }
        for future in as_completed(futures):
            if stop_requested is not None and stop_requested():
                for pending in futures:
                    pending.cancel()
                break
            if future.cancelled():
                continue
            try:
                if future.result():
                    found.add(futures[future])
            except OSError:
                continue
    finally:
        pool.shutdown(wait=True)
    return [host for host in candidates if host in found]


def scan_subnet_for_port(
    addresses: Sequence[str],
    port: int = DEFAULT_WIFI_PORT,
    timeout: float = 0.25,
    max_workers: int = 64,
    stop_requested: Optional[Callable[[], bool]] = None,
) -> List[str]:
    """Scan IPv4 subnets of local ``addresses`` for open ADB TCP ports."""
    prefixes = interface_ipv4_prefixes()
    seen_subnets: Set[str] = set()
    hosts: List[str] = []
    for address in addresses:
        prefix = prefixes.get(address, SCAN_PREFIX)
        try:
            network = ipaddress.ip_network(f"{address}/{prefix}", strict=False)
        except ValueError:
            continue
        key = str(network)
        if key in seen_subnets:
            continue
        seen_subnets.add(key)
        for host in subnet_hosts(address, prefix):
            if host != address and host not in hosts:
                hosts.append(host)
    return scan_hosts_for_port(
        hosts,
        port=port,
        timeout=timeout,
        max_workers=max_workers,
        stop_requested=stop_requested,
    )


def discover_wifi_devices(
    port: int = DEFAULT_WIFI_PORT,
    scan_subnet: bool = True,
    mdns_timeout: float = 5.0,
    connect_timeout: float = 0.25,
    stop_requested: Optional[Callable[[], bool]] = None,
    resolve_names: bool = True,
) -> List[DiscoveredDevice]:
    """Find ADB Wi-Fi devices via mDNS and an optional local subnet scan."""
    devices: List[DiscoveredDevice] = []
    seen: Set[str] = set()

    def add(address: str, name: str = "") -> None:
        if address not in seen:
            seen.add(address)
            devices.append(DiscoveredDevice(address=address, name=name))

    if stop_requested is None or not stop_requested():
        output = query_mdns_services(
            timeout=mdns_timeout, stop_requested=stop_requested
        )
        for device in parse_mdns_devices(output):
            add(device.address, device.name)

    if scan_subnet and (stop_requested is None or not stop_requested()):
        local_addresses = local_ipv4_addresses()
        hosts = scan_subnet_for_port(
            local_addresses,
            port=port,
            timeout=connect_timeout,
            stop_requested=stop_requested,
        )
        for host in hosts:
            add(f"{host}:{port}")
    if resolve_names and (stop_requested is None or not stop_requested()):
        devices = resolve_device_names(devices, stop_requested=stop_requested)
    return devices


class DeviceDiscoveryWorker(QThread):
    """Run Wi-Fi device discovery in a background thread."""

    discovered = pyqtSignal(list)
    failed = pyqtSignal(str)
    done = pyqtSignal()

    def __init__(
        self,
        port: int = DEFAULT_WIFI_PORT,
        scan_subnet: bool = True,
        parent=None,
    ):
        super().__init__(parent)
        self.port = port
        self.scan_subnet = scan_subnet
        self._cancelled = False

    def cancel(self) -> None:
        """Ask the scan to stop before the next probe."""
        self._cancelled = True

    def run(self) -> None:
        try:
            addresses = discover_wifi_devices(
                port=self.port,
                scan_subnet=self.scan_subnet,
                stop_requested=lambda: self._cancelled,
            )
            if not self._cancelled:
                self.discovered.emit(addresses)
        except Exception as exc:  # pragma: no cover - defensive
            self.failed.emit(str(exc))
        finally:
            self.done.emit()
