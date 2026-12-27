"""Helpers for choosing a file preview mode."""

from pathlib import PurePosixPath
from typing import Tuple

IMAGE_EXTENSIONS = {
    ".png",
    ".jpg",
    ".jpeg",
    ".webp",
    ".gif",
    ".bmp",
    ".ico",
    ".svg",
}
TEXT_EXTENSIONS = {
    ".txt",
    ".md",
    ".json",
    ".xml",
    ".csv",
    ".log",
    ".ini",
    ".conf",
    ".yaml",
    ".yml",
    ".js",
    ".py",
    ".html",
    ".htm",
    ".css",
    ".sh",
    ".cfg",
    ".toml",
    ".properties",
}
AUDIO_EXTENSIONS = {
    ".mp3",
    ".wav",
    ".ogg",
    ".oga",
    ".flac",
    ".m4a",
    ".aac",
    ".opus",
    ".mid",
}
VIDEO_EXTENSIONS = {
    ".mp4",
    ".mkv",
    ".webm",
    ".avi",
    ".mov",
    ".3gp",
    ".m4v",
    ".ts",
}


def detect_preview_kind(filename: str) -> str:
    """Return one of ``image``, ``text``, ``audio``, ``video`` or ``other``."""
    suffix = PurePosixPath(filename or "").suffix.lower()
    if suffix in IMAGE_EXTENSIONS:
        return "image"
    if suffix in TEXT_EXTENSIONS:
        return "text"
    if suffix in AUDIO_EXTENSIONS:
        return "audio"
    if suffix in VIDEO_EXTENSIONS:
        return "video"
    return "other"


def read_text_preview(path: str, max_bytes: int = 512 * 1024) -> Tuple[str, bool]:
    """Read a text file for preview; returns ``(text, truncated)``."""
    with open(path, "rb") as handle:
        data = handle.read(max_bytes + 1)
    truncated = len(data) > max_bytes
    if truncated:
        data = data[:max_bytes]
    return data.decode("utf-8", errors="replace"), truncated
