"""ADB controller for Android device management."""

import shlex
import shutil
import subprocess
from typing import Callable, Iterable, List, Optional, Sequence

from PyQt5.QtCore import QObject, QThread, pyqtSignal, pyqtSlot

from ..utils.threads import stop_thread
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
        self._process: Optional[subprocess.Popen] = None
        self._cancelled = False

    def cancel(self) -> None:
        """Terminate the running command so shutdown does not block."""
        self._cancelled = True
        process = self._process
        if process is not None and process.poll() is None:
            try:
                process.terminate()
            except OSError:
                pass

    def run(self) -> None:
        try:
            if self._cancelled:
                return
            self._process = subprocess.Popen(
                self.command,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            )
            try:
                stdout, stderr = self._process.communicate(timeout=self.timeout)
            except subprocess.TimeoutExpired:
                self._process.kill()
                self._process.communicate()
                self.failed.emit(f"Command timed out after {self.timeout}s")
                return
            if self._cancelled:
                return
            text = ((stdout or "") + (stderr or "")).strip()
            if is_command_failure(self._process.returncode, text):
                self.failed.emit(
                    text or f"adb exited with code {self._process.returncode}"
                )
            else:
                self.output.emit(text)
        except FileNotFoundError:
            self.failed.emit("adb")
        except Exception as exc:  # pragma: no cover - defensive
            if not self._cancelled:
                self.failed.emit(str(exc))
        finally:
            self._process = None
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
        self._process: Optional[subprocess.Popen] = None

    def cancel(self) -> None:
        """Request cancellation and terminate the current command."""
        self._cancelled = True
        process = self._process
        if process is not None and process.poll() is None:
            try:
                process.terminate()
            except OSError:
                pass

    def run(self) -> None:
        total = len(self.commands)
        completed = 0
        try:
            for label, command in self.commands:
                if self._cancelled:
                    break
                try:
                    self._process = subprocess.Popen(
                        list(command),
                        stdout=subprocess.PIPE,
                        stderr=subprocess.PIPE,
                        text=True,
                    )
                    try:
                        stdout, stderr = self._process.communicate(timeout=self.timeout)
                    except subprocess.TimeoutExpired:
                        self._process.kill()
                        self._process.communicate()
                        if self._cancelled:
                            break
                        self.item_done.emit(
                            label, False, f"Command timed out after {self.timeout}s"
                        )
                    else:
                        if self._cancelled:
                            break
                        text = ((stdout or "") + (stderr or "")).strip()
                        ok = not is_command_failure(self._process.returncode, text)
                        self.item_done.emit(
                            label, ok, text or f"exit code {self._process.returncode}"
                        )
                except FileNotFoundError:
                    if self._cancelled:
                        break
                    self.item_done.emit(label, False, "adb")
                except Exception as exc:  # pragma: no cover - defensive
                    if self._cancelled:
                        break
                    self.item_done.emit(label, False, str(exc))
                finally:
                    self._process = None
                completed += 1
                self.progress.emit(completed, total, label)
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
        worker.finished.connect(self._on_worker_finished)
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

    @pyqtSlot()
    def _on_worker_finished(self) -> None:
        """Release a worker only after its QThread has actually stopped."""
        worker = self.sender()
        self._callbacks.pop(id(worker), None)
        for index, item in enumerate(self.workers):
            if item is worker:
                del self.workers[index]
                break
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
        """Stop and release workers without destroying a running QThread."""
        for worker in list(self.workers):
            if worker.isRunning():
                try:
                    worker.finished.disconnect(self._on_worker_finished)
                except TypeError:
                    pass
                stop_thread(worker, timeout_ms=3000)
            else:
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
