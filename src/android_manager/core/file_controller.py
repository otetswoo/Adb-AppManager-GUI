"""Device file manager operations over ADB."""

import posixpath
from dataclasses import dataclass
from typing import List, Optional

from .adb_controller import AdbBatchWorker, AdbController

# Quick paths offered in the file browser.
REMOTE_ROOTS = (
    "/sdcard",
    "/storage/emulated/0",
    "/sdcard/Download",
    "/sdcard/DCIM",
    "/sdcard/Pictures",
    "/",
)


@dataclass
class FileEntry:
    """One entry returned by ``ls -la`` on the device."""

    name: str
    path: str
    is_dir: bool
    size: int
    modified: str
    permissions: str = ""


def parse_ls_output(output: str, base_path: str) -> List[FileEntry]:
    """Parse ``ls -la`` output into entries, folders first.

    Supports both numeric dates (``2026-12-25 10:30``) and month names
    (``Dec 25 10:30``) returned by toybox/toolbox ``ls``.
    """
    entries: List[FileEntry] = []
    for raw in (output or "").splitlines():
        line = raw.rstrip("\r")
        if not line.strip() or line.startswith("total "):
            continue
        parts = line.split(None, 7)
        if len(parts) < 8:
            continue
        perms, _links, _owner, _group, size_text, token5, token6, rest = parts
        if not perms or perms[0] not in "dl-bcps":
            continue
        if token5 and token5[0].isdigit():
            # Numeric date: "2026-12-25 10:00 name"
            date_text, time_text, name = token5, token6, rest
        else:
            # Month name: "Dec 25 10:00 name"
            tail = rest.split(None, 1)
            if len(tail) < 2:
                continue
            time_text, name = tail[0], tail[1]
            date_text = f"{token5} {token6}"
        name = name.strip()
        if " -> " in name:
            name = name.split(" -> ", 1)[0]
        if name in ("", ".", ".."):
            continue
        try:
            size = int(size_text)
        except ValueError:
            size = 0
        entries.append(
            FileEntry(
                name=name,
                path=posixpath.join(base_path.rstrip("/") or "/", name),
                is_dir=perms.startswith("d"),
                size=size,
                modified=f"{date_text} {time_text}",
                permissions=perms,
            )
        )
    entries.sort(key=lambda entry: (not entry.is_dir, entry.name.lower()))
    return entries


def format_size(size: int) -> str:
    """Format a byte count for the file table."""
    value = float(size)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if value < 1024 or unit == "TB":
            if unit == "B":
                return f"{int(value)} {unit}"
            return f"{value:.1f} {unit}"
        value /= 1024
    return f"{size} B"


def parent_path(path: str) -> str:
    """Return the parent directory of a remote path."""
    normalized = (path or "/").rstrip("/") or "/"
    if normalized == "/":
        return "/"
    return posixpath.dirname(normalized) or "/"


def join_path(directory: str, name: str) -> str:
    """Join a remote directory and a child name."""
    return posixpath.join(directory.rstrip("/") or "/", name)


def is_valid_name(name: str) -> bool:
    """Check that a new remote file/folder name is a single path component."""
    name = (name or "").strip()
    return (
        bool(name)
        and name not in (".", "..")
        and "/" not in name
        and "\x00" not in name
    )


class FileController:
    """ADB-backed file operations for one device at a time."""

    def __init__(self, adb: AdbController):
        self.adb = adb

    def list_dir(
        self,
        device: str,
        path: str,
        callback,
        error_callback=None,
    ):
        """List a directory on the device."""
        return self.adb.run_shell(
            device,
            "ls",
            "-la",
            path,
            callback=callback,
            error_callback=error_callback,
        )

    def pull(
        self,
        device: str,
        remote_path: str,
        local_path: str,
        callback=None,
        error_callback=None,
    ):
        """Download one file or directory to a local path."""
        args = self.adb.device_args(device) + ["pull", remote_path, local_path]
        return self.adb.run_raw(
            args, timeout=600, callback=callback, error_callback=error_callback
        )

    def pull_many(self, device: str, remote_paths: List[str], local_dir: str):
        """Download several remote items into a local directory."""
        device_args = self.adb.device_args(device)
        commands = []
        for remote in remote_paths:
            label = posixpath.basename(remote.rstrip("/")) or remote
            commands.append(
                (
                    label,
                    self.adb.get_adb_command(*device_args, "pull", remote, local_dir),
                )
            )
        return self.adb.run_batch(commands, timeout=600)

    def push_many(self, device: str, local_paths: List[str], remote_dir: str):
        """Upload local files into a remote directory."""
        device_args = self.adb.device_args(device)
        target = remote_dir if remote_dir.endswith("/") else remote_dir + "/"
        commands = []
        for local in local_paths:
            label = posixpath.basename(local)
            commands.append(
                (
                    label,
                    self.adb.get_adb_command(*device_args, "push", local, target),
                )
            )
        return self.adb.run_batch(commands, timeout=600)

    def delete_many(self, device: str, remote_paths: List[str]):
        """Delete remote files or directories recursively."""
        commands = [
            (path, AdbController.shell_command(device, "rm", "-rf", path))
            for path in remote_paths
        ]
        return self.adb.run_batch(commands, timeout=120)

    def mkdir(
        self,
        device: str,
        path: str,
        callback=None,
        error_callback=None,
    ):
        """Create a remote directory (with parents)."""
        return self.adb.run_shell(
            device,
            "mkdir",
            "-p",
            path,
            callback=callback,
            error_callback=error_callback,
        )

    def rename(
        self,
        device: str,
        old_path: str,
        new_path: str,
        callback=None,
        error_callback=None,
    ):
        """Rename or move a remote item."""
        return self.adb.run_shell(
            device,
            "mv",
            old_path,
            new_path,
            callback=callback,
            error_callback=error_callback,
        )


__all__ = [
    "FileEntry",
    "FileController",
    "REMOTE_ROOTS",
    "parse_ls_output",
    "format_size",
    "parent_path",
    "join_path",
    "is_valid_name",
    "AdbBatchWorker",
    "Optional",
]
