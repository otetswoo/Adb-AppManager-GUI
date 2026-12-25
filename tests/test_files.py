"""Tests for the device file manager core."""

from src.android_manager.core import adb_controller as adb_mod
from src.android_manager.core.adb_controller import AdbController
from src.android_manager.core.file_controller import (
    FileEntry,
    format_size,
    is_valid_name,
    join_path,
    parent_path,
    parse_ls_output,
)


def test_parse_ls_output_dirs_first():
    output = (
        "total 12\n"
        "-rw-rw---- 1 u0_a1 sdcard_rw 2048 2026-12-25 10:05 note.txt\n"
        "drwxrwx--x 2 root sdcard_rw 4096 2026-12-25 10:00 Download\n"
        "drwxrwx--x 2 root sdcard_rw 4096 2026-12-25 10:00 Android\n"
        "lrwxrwxrwx 1 root root 21 2026-12-25 10:00 sdcard -> /storage/self/primary\n"
        "ls: /missing: No such file or directory\n"
    )
    entries = parse_ls_output(output, "/sdcard")
    assert [e.name for e in entries] == ["Android", "Download", "note.txt", "sdcard"]
    assert entries[0].is_dir is True
    assert entries[0].path == "/sdcard/Android"
    note = next(e for e in entries if e.name == "note.txt")
    assert note.is_dir is False
    assert note.size == 2048
    assert note.modified == "2026-12-25 10:05"
    assert all(isinstance(e, FileEntry) for e in entries)


def test_parse_ls_output_month_names():
    output = (
        "drwxr-xr-x 2 root root 4096 Dec 25 10:00 Pictures\n"
        "-rw-r--r-- 1 root root 10 Dec 24 09:30 file.bin\n"
    )
    entries = parse_ls_output(output, "/storage/emulated/0")
    assert [e.name for e in entries] == ["Pictures", "file.bin"]
    assert entries[1].modified == "Dec 24 09:30"


def test_path_helpers():
    assert parent_path("/sdcard/Download/file.txt") == "/sdcard/Download"
    assert parent_path("/sdcard") == "/"
    assert parent_path("/") == "/"
    assert join_path("/sdcard", "Download") == "/sdcard/Download"
    assert join_path("/", "sdcard") == "/sdcard"


def test_is_valid_name():
    assert is_valid_name("Download")
    assert is_valid_name("my files 2")
    assert not is_valid_name("")
    assert not is_valid_name("   ")
    assert not is_valid_name(".")
    assert not is_valid_name("..")
    assert not is_valid_name("a/b")


def test_format_size():
    assert format_size(0) == "0 B"
    assert format_size(512) == "512 B"
    assert format_size(2048) == "2.0 KB"
    assert format_size(5 * 1024 * 1024) == "5.0 MB"


def test_shell_command_quotes_remote_arguments(monkeypatch):
    monkeypatch.setattr(adb_mod, "adb_binary", lambda: "/usr/bin/adb")
    command = AdbController.shell_command(
        "dev-1", "ls", "-la", "/sdcard/My Folder; rm -rf /"
    )
    assert command[:4] == ["/usr/bin/adb", "-s", "dev-1", "shell"]
    assert command[4] == "ls"
    assert command[5] == "-la"
    assert command[6] == "'/sdcard/My Folder; rm -rf /'"


def test_shell_command_rejects_injected_device_id(monkeypatch):
    monkeypatch.setattr(adb_mod, "adb_binary", lambda: "/usr/bin/adb")
    # Semicolon is stripped by sanitize_device_id before building the command
    command = AdbController.shell_command("dev;reboot", "ls", "/sdcard")
    assert command[2] == "devreboot"
