"""scrcpy integration: screen mirroring over USB or Wi-Fi.

The behaviour follows the author's existing helper scripts
(``scrcpy_usb2-1.sh``): before a session the device's stay-awake settings are
saved and overridden, and they are restored when scrcpy exits.
"""

import shutil
import subprocess
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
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

SOFTWARE_H264_ENCODER = "OMX.google.h264.encoder"
ENCODER_ERROR_MARKERS = (
    "start failed",
    "codecexception",
    "encoding error",
    "could not create default video encoder",
    "failed to initialize video",
    "video encoder",
)


def is_encoder_error(lines) -> bool:
    """Return True when scrcpy output indicates a broken hardware encoder."""
    text = "\n".join(lines or []).lower()
    return any(marker in text for marker in ENCODER_ERROR_MARKERS)


def last_error_line(lines) -> str:
    """Return the most useful error line from scrcpy output."""
    for line in reversed(list(lines or [])):
        text = str(line).strip()
        lowered = text.lower()
        if text and (
            "error" in lowered
            or "not supported" in lowered
            or "failed" in lowered
            or "could not" in lowered
            or "exception" in lowered
        ):
            return text
    return ""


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


def device_android_version(serial: str) -> Tuple[Optional[int], str]:
    """Return ``(sdk_level, release)`` of the connected ADB device."""
    adb = adb_binary_path()
    if not adb or not serial:
        return None, ""

    def _getprop(prop: str) -> str:
        try:
            result = subprocess.run(
                [adb, "-s", serial, "shell", "getprop", prop],
                capture_output=True,
                text=True,
                timeout=3,
            )
        except Exception:
            return ""
        value = (result.stdout or "").strip()
        return value.splitlines()[0].strip() if value else ""

    sdk_text = _getprop("ro.build.version.sdk")
    release = _getprop("ro.build.version.release")
    try:
        sdk = int(sdk_text) if sdk_text else None
    except ValueError:
        sdk = None
    return sdk, release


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
    keyboard_mode: str = "uhid"
    window_title: str = APP_NAME
    video_encoder: str = ""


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
    ]
    if options.keyboard_mode == "sdk":
        command.extend(["--keyboard=sdk", "--prefer-text"])
    else:
        command.append(f"--keyboard={options.keyboard_mode or 'uhid'}")
    if options.video_encoder:
        command.append(f"--video-encoder={options.video_encoder}")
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


@dataclass
class CameraOptions:
    """Parameters of a scrcpy camera / webcam session."""

    serial: str
    facing: str = "back"
    resolution: str = ""
    orientation: int = 90
    fps: int = 30
    audio: bool = True
    audio_source: str = "mic"
    audio_playback: bool = True
    record_path: str = ""
    v4l2_sink: str = ""
    window_title: str = APP_NAME


def build_camera_command(
    options: CameraOptions,
    scrcpy_path: str = "scrcpy",
) -> List[str]:
    """Build the scrcpy argument list for camera capture / webcam mode."""
    command = [
        scrcpy_path,
        f"--serial={options.serial}",
        "--video-source=camera",
    ]
    if options.facing:
        command.append(f"--camera-facing={options.facing}")
    if options.resolution:
        command.append(f"--camera-size={options.resolution}")
    if options.orientation is not None:
        command.append(f"--orientation={int(options.orientation)}")
    if options.fps:
        command.append(f"--camera-fps={options.fps}")
    if options.audio:
        command.append(f"--audio-source={options.audio_source}")
        if not options.audio_playback:
            command.append("--no-audio-playback")
    else:
        command.append("--no-audio")
    if options.record_path:
        command.append(f"--record={options.record_path}")
    if options.v4l2_sink:
        command.append(f"--v4l2-sink={options.v4l2_sink}")
    if options.window_title:
        command.append(f"--window-title={options.window_title}")
    return command


@lru_cache(maxsize=4)
def scrcpy_supports_v4l2(scrcpy_path: str = "scrcpy") -> bool:
    """Return True when the installed scrcpy can write to a v4l2 sink."""
    try:
        result = subprocess.run(
            [scrcpy_path, "--help"],
            capture_output=True,
            text=True,
            timeout=10,
        )
    except Exception:
        return False
    text = (result.stdout or "") + (result.stderr or "")
    return "--v4l2-sink" in text


def v4l2loopback_devices() -> List[str]:
    """List v4l2loopback device nodes currently exposed by the kernel."""
    devices: List[str] = []
    sys_dir = Path("/sys/class/video4linux")
    if not sys_dir.is_dir():
        return devices
    for entry in sorted(sys_dir.glob("video*")):
        try:
            name = (entry / "name").read_text(encoding="utf-8", errors="ignore").lower()
        except OSError:
            continue
        if any(
            token in name for token in ("loopback", "dummy video", "android camera")
        ):
            device = f"/dev/{entry.name}"
            if Path(device).exists():
                devices.append(device)
    return devices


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
            self._shell(
                "settings",
                "put",
                "global",
                "stay_on_while_plugged_in",
                STAY_ON_WHILE_PLUGGED_IN_FORCED,
            )
            self._shell(
                "settings",
                "put",
                "system",
                "screen_off_timeout",
                SCREEN_OFF_TIMEOUT_MAX,
            )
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
                self._shell(
                    "settings", "put", "system", "screen_off_timeout", screen.strip()
                )
            if self._is_number(stay):
                self._shell(
                    "settings",
                    "put",
                    "global",
                    "stay_on_while_plugged_in",
                    stay.strip(),
                )
            self._shell("cmd", "deviceidle", "enable")
        except Exception:
            pass


_DETACHED_SESSIONS: List["ScrcpySession"] = []


class ScrcpySession(QThread):
    """Run a scrcpy process and restore device settings on exit."""

    log = pyqtSignal(str)
    started_session = pyqtSignal()
    failed = pyqtSignal(str)
    finished_session = pyqtSignal(int)

    def __init__(self, options, parent=None, command_builder=None):
        super().__init__(parent)
        self.options = options
        self._command_builder = command_builder or build_scrcpy_command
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
        if getattr(self.options, "stay_awake", False) and adb:
            guard = DevicePowerGuard(adb, self.options.serial)
            guard.apply()
        try:
            command = self._command_builder(self.options, scrcpy)
            self.log.emit(" ".join(command))
            self._process = subprocess.Popen(
                command,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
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
            process = self._process
            if process is not None and process.poll() is None:
                try:
                    process.kill()
                except Exception:
                    pass
            if guard is not None:
                guard.restore()

    def stop(self, force: bool = False) -> None:
        """Ask scrcpy to close; force sends SIGKILL to the process."""
        self._cancelled = True
        process = self._process
        if process is not None and process.poll() is None:
            try:
                if force:
                    process.kill()
                    if process.stdout is not None:
                        process.stdout.close()
                else:
                    process.terminate()
            except Exception:
                pass

    def stop_and_wait(
        self, timeout_ms: int = 1500, kill_timeout_ms: int = 1000
    ) -> bool:
        """Stop scrcpy and wait for the thread, escalating to SIGKILL.

        Returns True when the worker thread has finished.
        """
        if not self.isRunning():
            return True
        self.stop()
        if self.wait(timeout_ms):
            return True
        self.stop(force=True)
        return bool(self.wait(kill_timeout_ms))

    def detach(self) -> None:
        """Detach a still-running thread so widget destruction cannot abort Qt."""
        if self in _DETACHED_SESSIONS:
            return
        self.setParent(None)
        _DETACHED_SESSIONS.append(self)

        def cleanup(session=self):
            if session in _DETACHED_SESSIONS:
                _DETACHED_SESSIONS.remove(session)
            session.deleteLater()

        self.finished.connect(cleanup)
