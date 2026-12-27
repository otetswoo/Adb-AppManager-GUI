"""ADB controller for Android device management."""

import shlex
import shutil
import subprocess
from typing import Callable, Iterable, List, Optional, Sequence

from PyQt5.QtCore import QObject, QThread, pyqtSignal, pyqtSlot

from ..utils.validators import (
    sanitize_device_id,
    validate_apk_path,
    validate_package_name,
    validate_wifi_address,
)
from .adb_parser import (
    is_command_failure,
    is_system_path,
    parse_disabled_packages,
    parse_packages_with_paths,
)
from .device_discovery import DeviceDiscoveryWorker
from ..utils.constants import (
    PM_USER_ID,
    STATUS_DISABLED,
    STATUS_ENABLED,
    TYPE_SYSTEM,
    TYPE_USER,
)


class PackageInfo:
    """Package information container."""

    __slots__ = ("package", "status", "app_type", "path", "label")

    def __init__(
        self,
        package: str,
        status: str,
        app_type: str,
        path: str,
        label: str = "",
    ):
        self.package = package
        self.status = status
        self.app_type = app_type
        self.path = path
        self.label = label


def adb_binary() -> str:
    """Return the ADB executable path or raise a clear error."""
    path = shutil.which("adb")
    if not path:
        raise FileNotFoundError("adb")
    return path


class AdbWorker(QThread):
    """Run a single ADB command in a background thread."""

    output = pyqtSignal(str)
    failed = pyqtSignal(str)
    done = pyqtSignal()

    def __init__(self, command: Sequence[str], timeout: int = 30, parent=None):
        super().__init__(parent)
        self.command = list(command)
        self.timeout = timeout

    def run(self) -> None:
        try:
            result = subprocess.run(
                self.command,
                capture_output=True,
                text=True,
                timeout=self.timeout,
            )
            text = ((result.stdout or "") + (result.stderr or "")).strip()
            if is_command_failure(result.returncode, text):
                self.failed.emit(text or f"adb exited with code {result.returncode}")
            else:
                self.output.emit(text)
        except FileNotFoundError:
            self.failed.emit("adb")
        except subprocess.TimeoutExpired:
            self.failed.emit(f"Command timed out after {self.timeout}s")
        except Exception as exc:  # pragma: no cover - defensive
            self.failed.emit(str(exc))
        finally:
            self.done.emit()


class AdbBatchWorker(QThread):
    """Run several ADB commands sequentially in one background thread.

    Each entry is a ``(label, argv)`` pair. Per-item results are reported via
    ``item_done``; ``progress`` reports ``(completed, total, label)``.
    """

    progress = pyqtSignal(int, int, str)
    item_done = pyqtSignal(str, bool, str)
    done = pyqtSignal()

    def __init__(self, commands: Sequence[tuple], timeout: int = 60, parent=None):
        super().__init__(parent)
        self.commands = list(commands)
        self.timeout = timeout
        self._cancelled = False

    def cancel(self) -> None:
        """Request cancellation; current subprocess is allowed to finish."""
        self._cancelled = True

    def run(self) -> None:
        total = len(self.commands)
        completed = 0
        try:
            for label, command in self.commands:
                if self._cancelled:
                    break
                try:
                    result = subprocess.run(
                        list(command),
                        capture_output=True,
                        text=True,
                        timeout=self.timeout,
                    )
                    text = ((result.stdout or "") + (result.stderr or "")).strip()
                    ok = not is_command_failure(result.returncode, text)
                    self.item_done.emit(
                        label, ok, text or f"exit code {result.returncode}"
                    )
                except FileNotFoundError:
                    self.item_done.emit(label, False, "adb")
                    ok = False
                except subprocess.TimeoutExpired:
                    self.item_done.emit(
                        label, False, f"Command timed out after {self.timeout}s"
                    )
                    ok = False
                except Exception as exc:  # pragma: no cover - defensive
                    self.item_done.emit(label, False, str(exc))
                    ok = False
                completed += 1
                self.progress.emit(completed, total, label)
                del ok
        finally:
            self.done.emit()


class AdbController(QObject):
    """Controller for ADB operations.

    The controller lives in the GUI thread, so per-command callbacks are
    invoked there through queued signal/slot connections.
    """

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.workers: List[QThread] = []
        self._callbacks: dict = {}

    # -- helpers ---------------------------------------------------------
    @staticmethod
    def adb_available() -> bool:
        return shutil.which("adb") is not None

    @staticmethod
    def get_adb_command(*args: str) -> List[str]:
        """Build an ADB command argument list."""
        return [adb_binary(), *args]

    @staticmethod
    def shell_command(device: str, *remote_args: str) -> List[str]:
        """Build an ``adb shell`` command with safely quoted remote arguments.

        ``adb shell`` joins its arguments into a command line executed on the
        device, so every remote argument is quoted with ``shlex.quote``.
        """
        serial = sanitize_device_id(device)
        if not serial:
            raise ValueError("Invalid device id")
        return [
            adb_binary(),
            "-s",
            serial,
            "shell",
            *(shlex.quote(str(arg)) for arg in remote_args),
        ]

    def run_command(
        self,
        command: Sequence[str],
        timeout: int = 30,
        callback: Optional[Callable[[str], None]] = None,
        error_callback: Optional[Callable[[str], None]] = None,
    ) -> AdbWorker:
        """Run an arbitrary prepared command list."""
        return self._run(
            command, timeout=timeout, callback=callback, error_callback=error_callback
        )

    def run_shell(
        self,
        device: str,
        *remote_args: str,
        timeout: int = 30,
        callback: Optional[Callable[[str], None]] = None,
        error_callback: Optional[Callable[[str], None]] = None,
    ) -> AdbWorker:
        """Run a shell command on the device with quoted arguments."""
        return self._run(
            self.shell_command(device, *remote_args),
            timeout=timeout,
            callback=callback,
            error_callback=error_callback,
        )

    def run_raw(
        self,
        args: Sequence[str],
        timeout: int = 30,
        callback: Optional[Callable[[str], None]] = None,
        error_callback: Optional[Callable[[str], None]] = None,
    ) -> AdbWorker:
        """Run an ADB subcommand such as ``pull`` or ``push``."""
        return self._run(
            self.get_adb_command(*args),
            timeout=timeout,
            callback=callback,
            error_callback=error_callback,
        )

    def run_batch(
        self,
        commands: Sequence[tuple],
        timeout: int = 60,
    ) -> AdbBatchWorker:
        """Start a sequential batch worker and track it."""
        worker = AdbBatchWorker(commands, timeout=timeout)
        self._start_worker(worker)
        return worker

    def device_args(self, device: str) -> List[str]:
        """Return ``-s <serial>`` arguments for a validated device id."""
        return self._device_args(device)

    def _run(
        self,
        command: Sequence[str],
        timeout: int = 30,
        callback: Optional[Callable[[str], None]] = None,
        error_callback: Optional[Callable[[str], None]] = None,
    ) -> AdbWorker:
        worker = AdbWorker(command, timeout=timeout)
        self._callbacks[id(worker)] = (callback, error_callback)
        worker.output.connect(self._on_worker_output)
        worker.failed.connect(self._on_worker_failed)
        self._start_worker(worker)
        return worker

    def _start_worker(self, worker: QThread) -> None:
        worker.done.connect(self._on_worker_done)
        self.workers.append(worker)
        worker.start()

    @pyqtSlot(str)
    def _on_worker_output(self, text: str) -> None:
        worker = self.sender()
        callback = self._callbacks.get(id(worker), (None, None))[0]
        if callback is not None:
            callback(text)

    @pyqtSlot(str)
    def _on_worker_failed(self, message: str) -> None:
        worker = self.sender()
        error_callback = self._callbacks.get(id(worker), (None, None))[1]
        if error_callback is not None:
            error_callback(message)

    @pyqtSlot()
    def _on_worker_done(self) -> None:
        worker = self.sender()
        self._callbacks.pop(id(worker), None)
        if worker in self.workers:
            self.workers.remove(worker)
        if isinstance(worker, QObject):
            worker.deleteLater()

    def _device_args(self, device: str) -> List[str]:
        serial = sanitize_device_id(device)
        if not serial:
            raise ValueError("Invalid device id")
        return ["-s", serial]

    # -- device queries --------------------------------------------------
    def get_devices(
        self,
        callback: Optional[Callable[[str], None]] = None,
        error_callback: Optional[Callable[[str], None]] = None,
    ) -> AdbWorker:
        """List connected devices."""
        return self._run(
            self.get_adb_command("devices"),
            callback=callback,
            error_callback=error_callback,
        )

    def get_packages(
        self,
        device: str,
        user_id: str = PM_USER_ID,
        callback: Optional[Callable[[str], None]] = None,
        error_callback: Optional[Callable[[str], None]] = None,
    ) -> AdbWorker:
        """List installed packages with their APK paths."""
        command = self.get_adb_command(
            *self._device_args(device),
            "shell",
            "pm",
            "list",
            "packages",
            "-f",
            "--user",
            user_id,
        )
        return self._run(command, callback=callback, error_callback=error_callback)

    def get_disabled_packages(
        self,
        device: str,
        user_id: str = PM_USER_ID,
        callback: Optional[Callable[[str], None]] = None,
        error_callback: Optional[Callable[[str], None]] = None,
    ) -> AdbWorker:
        """List disabled packages."""
        command = self.get_adb_command(
            *self._device_args(device),
            "shell",
            "pm",
            "list",
            "packages",
            "-d",
            "--user",
            user_id,
        )
        return self._run(command, callback=callback, error_callback=error_callback)

    def get_device_properties(
        self,
        device: str,
        callback: Optional[Callable[[str], None]] = None,
        error_callback: Optional[Callable[[str], None]] = None,
    ) -> AdbWorker:
        """Read device properties."""
        command = self.get_adb_command(
            *self._device_args(device),
            "shell",
            "getprop",
        )
        return self._run(command, callback=callback, error_callback=error_callback)

    # -- single actions --------------------------------------------------
    def change_package_state(
        self,
        device: str,
        action: str,
        package: str,
        user_id: str = PM_USER_ID,
        callback: Optional[Callable[[str], None]] = None,
        error_callback: Optional[Callable[[str], None]] = None,
    ) -> Optional[AdbWorker]:
        """Enable or disable a single package."""
        if not validate_package_name(package):
            if error_callback:
                error_callback(f"Invalid package name: {package}")
            return None
        pm_action = "disable-user" if action == "disable" else "enable"
        command = self.get_adb_command(
            *self._device_args(device),
            "shell",
            "pm",
            pm_action,
            "--user",
            user_id,
            package,
        )
        return self._run(command, callback=callback, error_callback=error_callback)

    def uninstall_package(
        self,
        device: str,
        package: str,
        user_id: str = PM_USER_ID,
        callback: Optional[Callable[[str], None]] = None,
        error_callback: Optional[Callable[[str], None]] = None,
    ) -> Optional[AdbWorker]:
        """Uninstall a single package for the given user."""
        if not validate_package_name(package):
            if error_callback:
                error_callback(f"Invalid package name: {package}")
            return None
        command = self.get_adb_command(
            *self._device_args(device),
            "shell",
            "pm",
            "uninstall",
            "--user",
            user_id,
            package,
        )
        return self._run(command, callback=callback, error_callback=error_callback)

    def install_apk(
        self,
        device: str,
        apk_path: str,
        callback: Optional[Callable[[str], None]] = None,
        error_callback: Optional[Callable[[str], None]] = None,
    ) -> Optional[AdbWorker]:
        """Install an APK file."""
        if not validate_apk_path(apk_path):
            if error_callback:
                error_callback(f"Invalid APK path: {apk_path}")
            return None
        command = self.get_adb_command(
            *self._device_args(device),
            "install",
            "-r",
            apk_path,
        )
        return self._run(
            command, timeout=180, callback=callback, error_callback=error_callback
        )

    def export_apk(
        self,
        device: str,
        package: str,
        output_path: str,
        callback: Optional[Callable[[str], None]] = None,
        error_callback: Optional[Callable[[str], None]] = None,
    ) -> Optional[AdbWorker]:
        """Export the base APK of a package to a local file."""
        if not validate_package_name(package):
            if error_callback:
                error_callback(f"Invalid package name: {package}")
            return None

        path_command = self.get_adb_command(
            *self._device_args(device),
            "shell",
            "pm",
            "path",
            package,
        )

        def handle_path_output(output: str) -> None:
            apk_remote = ""
            for line in output.splitlines():
                line = line.strip()
                if line.startswith("package:"):
                    apk_remote = line.removeprefix("package:").strip()
                    break
            if not apk_remote:
                if error_callback:
                    error_callback(f"Package not found: {package}")
                return
            pull_command = self.get_adb_command(
                *self._device_args(device),
                "pull",
                apk_remote,
                output_path,
            )
            self._run(
                pull_command,
                timeout=180,
                callback=callback,
                error_callback=error_callback,
            )

        return self._run(
            path_command, callback=handle_path_output, error_callback=error_callback
        )

    # -- batch actions ---------------------------------------------------
    def change_package_state_many(
        self,
        device: str,
        action: str,
        packages: Iterable[str],
        user_id: str = PM_USER_ID,
    ) -> Optional[AdbBatchWorker]:
        """Build a sequential batch worker to enable or disable packages."""
        pm_action = "disable-user" if action == "disable" else "enable"
        device_args = self._device_args(device)
        commands = []
        for package in packages:
            if not validate_package_name(package):
                continue
            commands.append(
                (
                    package,
                    self.get_adb_command(
                        *device_args,
                        "shell",
                        "pm",
                        pm_action,
                        "--user",
                        user_id,
                        package,
                    ),
                )
            )
        if not commands:
            return None
        worker = AdbBatchWorker(commands)
        self._start_worker(worker)
        return worker

    def uninstall_many(
        self,
        device: str,
        packages: Iterable[str],
        user_id: str = PM_USER_ID,
    ) -> Optional[AdbBatchWorker]:
        """Build a sequential batch worker to uninstall packages."""
        device_args = self._device_args(device)
        commands = []
        for package in packages:
            if not validate_package_name(package):
                continue
            commands.append(
                (
                    package,
                    self.get_adb_command(
                        *device_args,
                        "shell",
                        "pm",
                        "uninstall",
                        "--user",
                        user_id,
                        package,
                    ),
                )
            )
        if not commands:
            return None
        worker = AdbBatchWorker(commands)
        self._start_worker(worker)
        return worker

    # -- wireless ADB ----------------------------------------------------
    def connect_wifi(
        self,
        address: str,
        callback: Optional[Callable[[str], None]] = None,
        error_callback: Optional[Callable[[str], None]] = None,
    ) -> Optional[AdbWorker]:
        """Connect to a device over Wi-Fi via ``adb connect``."""
        address = (address or "").strip()
        if not validate_wifi_address(address):
            if error_callback:
                error_callback(f"Invalid Wi-Fi address: {address}")
            return None
        command = self.get_adb_command("connect", address)
        return self._run(
            command, timeout=15, callback=callback, error_callback=error_callback
        )

    def discover_wifi_devices(
        self,
        callback: Optional[Callable[[list], None]] = None,
        error_callback: Optional[Callable[[str], None]] = None,
    ) -> DeviceDiscoveryWorker:
        """Search for Wi-Fi ADB devices via mDNS and a local subnet scan."""
        worker = DeviceDiscoveryWorker()
        self._callbacks[id(worker)] = (callback, error_callback)
        worker.discovered.connect(self._on_discovery_results)
        worker.failed.connect(self._on_worker_failed)
        self._start_worker(worker)
        return worker

    @pyqtSlot(list)
    def _on_discovery_results(self, addresses: list) -> None:
        worker = self.sender()
        callback = self._callbacks.get(id(worker), (None, None))[0]
        if callback is not None:
            callback(addresses)

    def cleanup(self) -> None:
        """Stop and release all running workers."""
        for worker in list(self.workers):
            if worker.isRunning():
                if isinstance(worker, (AdbBatchWorker, DeviceDiscoveryWorker)):
                    worker.cancel()
                worker.quit()
                worker.wait(2000)
            worker.deleteLater()
        self.workers.clear()
        self._callbacks.clear()


def build_package_list(
    packages_output: str,
    disabled_output: str,
    labels: Optional[dict] = None,
) -> List[PackageInfo]:
    """Combine package and disabled-package listings into sorted metadata."""
    packages = parse_packages_with_paths(packages_output)
    disabled = parse_disabled_packages(disabled_output)
    labels = labels or {}
    result = []
    for package, path in packages.items():
        result.append(
            PackageInfo(
                package=package,
                status=STATUS_DISABLED if package in disabled else STATUS_ENABLED,
                app_type=TYPE_SYSTEM if is_system_path(path) else TYPE_USER,
                path=path,
                label=labels.get(package, ""),
            )
        )
    result.sort(key=lambda item: item.package)
    return result
