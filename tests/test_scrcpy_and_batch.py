"""Tests for the scrcpy command builder and batch worker."""

from src.android_manager.core.adb_controller import AdbBatchWorker
from src.android_manager.core.scrcpy_controller import (
    DevicePowerGuard,
    MirrorOptions,
    build_scrcpy_command,
)


def test_build_scrcpy_command_defaults():
    options = MirrorOptions(serial="emulator-5554")
    cmd = build_scrcpy_command(options, "scrcpy")
    assert cmd[0] == "scrcpy"
    assert "--serial=emulator-5554" in cmd
    assert "--video-bit-rate=2M" in cmd
    assert "--max-size=720" in cmd
    assert "--keyboard=uhid" in cmd
    assert "--show-touches" in cmd
    assert "--stay-awake" in cmd
    assert "--turn-screen-off" not in cmd
    assert "--audio-source=playback" not in cmd


def test_build_scrcpy_command_all_options():
    options = MirrorOptions(
        serial="192.168.1.50:5555",
        turn_screen_off=True,
        stay_awake=False,
        audio_playback=True,
        show_touches=False,
        video_bitrate="4M",
        max_size=0,
        window_title="My Phone",
    )
    cmd = build_scrcpy_command(options, "/usr/bin/scrcpy")
    assert cmd[0] == "/usr/bin/scrcpy"
    assert "--serial=192.168.1.50:5555" in cmd
    assert "--video-bit-rate=4M" in cmd
    assert "--turn-screen-off" in cmd
    assert "--audio-source=playback" in cmd
    assert "--window-title=My Phone" in cmd
    assert not any(arg.startswith("--max-size") for arg in cmd)
    assert "--show-touches" not in cmd
    assert "--stay-awake" not in cmd


def test_power_guard_numeric_check():
    assert DevicePowerGuard._is_number("2147483647")
    assert DevicePowerGuard._is_number("-1")
    assert not DevicePowerGuard._is_number("")
    assert not DevicePowerGuard._is_number("null")
    assert not DevicePowerGuard._is_number("123; reboot")


def test_batch_worker_success_and_failure():
    commands = [
        ("ok-item", ["python3", "-c", "print('Success')"]),
        ("bad-item", ["python3", "-c", "import sys; print('Failure [TEST]'); sys.exit(0)"]),
    ]
    results = []
    progress = []
    worker = AdbBatchWorker(commands)
    worker.item_done.connect(lambda label, ok, msg: results.append((label, ok)))
    worker.progress.connect(lambda done, total, label: progress.append((done, total, label)))
    # Run synchronously: signals are delivered directly in this thread.
    worker.run()
    assert results == [("ok-item", True), ("bad-item", False)]
    assert progress[-1] == (2, 2, "bad-item")


def test_batch_worker_cancel():
    results = []
    worker = AdbBatchWorker([("a", ["python3", "-c", "print('ok')"])])
    worker.item_done.connect(lambda label, ok, msg: results.append(label))
    worker.cancel()
    worker.run()
    assert results == []
