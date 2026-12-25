"""scrcpy integration: screen mirroring over USB or Wi-Fi.

The behaviour follows the author's existing helper scripts
(``scrcpy_usb2-1.sh``): before a session the device's stay-awake settings are
saved and overridden, and they are restored when scrcpy exits.
"""

import shutil
import subprocess
from dataclasses import dataclass
from typing import List, Optional, Tuple

from PyQt5.QtCore import QThread, pyqtSignal

from ..utils.constants import (
    APP_NAME,
    DEFAULT_SCRCPY_BITRATE,
    DEFAULT_SCRCPY_MAX_SIZE,
)
from ..utils.validators import is_wireless_serial

SCREEN_OFF_TIMEOUT_MAX = "2147483647"
STAY_ON_WHILE_PLUGGED_IN_FORCED = "3"

# Automatic quality presets: wireless ADB is slower and less stable than USB.
AUTO_QUALITY_BY_CONNECTION = {
    "usb": ("8M", 1080),
    "wireless": ("2M", 720),
}


def auto_quality_for(serial: str) -> Tuple[str, int]:
    """Return ``(video_bitrate, max_size)`` for the device connection type."""
    kind = "wireless" if is_wireless_serial(serial) else "usb"
    return AUTO_QUALITY_BY_CONNECTION[kind]


def scrcpy_binary() -> Optional[str]:
    """Return the scrcpy executable path if installed."""
    return shutil.which("scrcpy")


def adb_binary_path() -> Optional[str]:
    """Return the adb executable path if installed."""
    return shutil.which("adb")


@dataclass
class MirrorOptions:
    """Parameters of a scrcpy session."""

    serial: str
    turn_screen_off: bool = False
    stay_awake: bool = True
    audio_playback: bool = False
    show_touches: bool = True
    video_bitrate: str = DEFAULT_SCRCPY_BITRATE
    max_size: int = DEFAULT_SCRCPY_MAX_SIZE  # 0 means native size
    auto_quality: bool = False
    window_title: str = APP_NAME


def build_scrcpy_command(
    options: MirrorOptions,
    scrcpy_path: str = "scrcpy",
) -> List[str]:
    """Build the scrcpy argument list for the given options."""
    bitrate = options.video_bitrate
    max_size = options.max_size
    if options.auto_quality:
        bitrate, max_size = auto_quality_for(options.serial)
    command = [
        scrcpy_path,
        f"--serial={options.serial}",
        f"--video-bit-rate={bitrate}",
        "--keyboard=uhid",
    ]
    if max_size and max_size > 0:
        command.append(f"--max-size={max_size}")
    if options.show_touches:
        command.append("--show-touches")
    if options.turn_screen_off:
        command.append("--turn-screen-off")
    if options.stay_awake:
        command.append("--stay-awake")
    if options.audio_playback:
        command.append("--audio-source=playback")
    if options.window_title:
        command.append(f"--window-title={options.window_title}")
    return command


class DevicePowerGuard:
    """Saves and restores device power settings around a scrcpy session."""

    def __init__(self, adb_path: str, serial: str):
        self.adb_path = adb_path
        self.serial = serial
        self._saved: dict = {}
        self._applied = False

    def _shell(self, *args: str, timeout: int = 15) -> str:
        result = subprocess.run(
            [self.adb_path, "-s", self.serial, "shell", *args],
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        return (result.stdout or "").strip()

    @staticmethod
    def _is_number(value: str) -> bool:
        value = (value or "").strip()
        return bool(value) and value.lstrip("-").isdigit()

    def apply(self) -> bool:
        """Save original values and switch the device to stay-awake mode."""
        try:
            screen = self._shell("settings", "get", "system", "screen_off_timeout")
            stay = self._shell("settings", "get", "global", "stay_on_while_plugged_in")
            self._saved = {
                "screen_off_timeout": screen,
                "stay_on_while_plugged_in": stay,
            }
            self._shell("cmd", "deviceidle", "disable")
            self._shell("settings", "put", "global", "stay_on_while_plugged_in",
                        STAY_ON_WHILE_PLUGGED_IN_FORCED)
            self._shell("settings", "put", "system", "screen_off_timeout",
                        SCREEN_OFF_TIMEOUT_MAX)
            self._applied = True
            return True
        except Exception:
            self._applied = False
            return False

    def restore(self) -> None:
        """Restore the saved settings (safe to call multiple times)."""
        if not self._applied:
            return
        self._applied = False
        try:
            screen = self._saved.get("screen_off_timeout", "")
            stay = self._saved.get("stay_on_while_plugged_in", "")
            if self._is_number(screen):
                self._shell("settings", "put", "system", "screen_off_timeout", screen.strip())
            if self._is_number(stay):
                self._shell("settings", "put", "global", "stay_on_while_plugged_in", stay.strip())
            self._shell("cmd", "deviceidle", "enable")
        except Exception:
            pass


class ScrcpySession(QThread):
    """Run a scrcpy process and restore device settings on exit."""

    log = pyqtSignal(str)
    started_session = pyqtSignal()
    failed = pyqtSignal(str)
    finished_session = pyqtSignal(int)

    def __init__(self, options: MirrorOptions, parent=None):
        super().__init__(parent)
        self.options = options
        self._process: Optional[subprocess.Popen] = None
        self.pid: Optional[int] = None
        self._cancelled = False

    def run(self) -> None:
        scrcpy = scrcpy_binary()
        if not scrcpy:
            self.failed.emit("scrcpy not found")
            return
        adb = adb_binary_path()
        guard = None
        if self.options.stay_awake and adb:
            guard = DevicePowerGuard(adb, self.options.serial)
            guard.apply()
        try:
            command = build_scrcpy_command(self.options, scrcpy)
            self.log.emit(" ".join(command))
            self._process = subprocess.Popen(
                command,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
            )
            self.pid = self._process.pid
            self.started_session.emit()
            if self._process.stdout is not None:
                for line in self._process.stdout:
                    line = line.rstrip("\n")
                    if line:
                        self.log.emit(line)
            returncode = self._process.wait()
            self.finished_session.emit(returncode)
        except FileNotFoundError:
            self.failed.emit("scrcpy not found")
        except Exception as exc:  # pragma: no cover - defensive
            self.failed.emit(str(exc))
        finally:
            if guard is not None:
                guard.restore()

    def stop(self) -> None:
        """Ask scrcpy to close; the session then restores device settings."""
        self._cancelled = True
        process = self._process
        if process is not None and process.poll() is None:
            try:
                process.terminate()
            except Exception:
                pass
