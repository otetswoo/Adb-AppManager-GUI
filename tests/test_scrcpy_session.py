"""Regression tests for scrcpy process shutdown without Qt thread aborts."""

import time

from src.android_manager.core import scrcpy_controller as sc


def test_stop_and_wait_kills_process_ignoring_sigterm(tmp_path, monkeypatch):
    script = tmp_path / "fake-scrcpy"
    script.write_text("#!/bin/sh\ntrap '' TERM\nexec sleep 30\n", encoding="utf-8")
    script.chmod(0o755)
    monkeypatch.setattr(sc, "scrcpy_binary", lambda: str(script))
    monkeypatch.setattr(sc, "adb_binary_path", lambda: None)

    session = sc.ScrcpySession(sc.MirrorOptions(serial="dev", stay_awake=False))
    session.start()
    deadline = time.time() + 3
    while time.time() < deadline:
        process = session._process
        if process is not None and process.poll() is None:
            break
        time.sleep(0.01)

    assert session._process is not None
    assert session.isRunning()
    assert session.stop_and_wait(timeout_ms=200, kill_timeout_ms=1500) is True
    assert session.isRunning() is False
    assert session._process.poll() is not None
    session.wait(1000)
