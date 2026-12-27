"""Loader and updater for Universal Android Debloater lists."""

import json
import logging
import os
import tempfile
import urllib.request
from pathlib import Path
from typing import Dict, List, Optional

from PyQt5.QtCore import QThread, pyqtSignal

logger = logging.getLogger(__name__)

UAD_SOURCE_URL = (
    "https://raw.githubusercontent.com/Universal-Debloater-Alliance/"
    "universal-android-debloater-next-generation/main/resources/assets/uad_lists.json"
)
MAX_UAD_BYTES = 16 * 1024 * 1024
DOWNLOAD_TIMEOUT = 30


def user_uad_path() -> Path:
    """Return the writable user-level location of the downloaded UAD list."""
    base = os.environ.get("XDG_DATA_HOME") or os.path.join(
        os.path.expanduser("~"), ".local", "share"
    )
    return Path(base) / "android-manager" / "uad_lists.json"


def parse_uad_entries(data) -> List[dict]:
    """Validate raw UAD JSON data and return its entries.

    The upstream list is a JSON object keyed by package name, while older
    snapshots use a JSON array whose entries contain an ``id`` field.
    """
    entries: List[dict] = []
    if isinstance(data, dict):
        if not data:
            raise ValueError("UAD list must not be empty")
        for package, raw_entry in data.items():
            if not isinstance(package, str) or not package.strip():
                raise ValueError("UAD entry has no package id")
            if not isinstance(raw_entry, dict):
                raise ValueError(f"UAD entry {package} is not an object")
            entry = dict(raw_entry)
            entry["id"] = package
            entries.append(entry)
        return entries
    if not isinstance(data, list) or not data:
        raise ValueError("UAD list must be a non-empty JSON array or object")
    for index, entry in enumerate(data):
        if not isinstance(entry, dict):
            raise ValueError(f"UAD entry #{index} is not an object")
        package = entry.get("id")
        if not isinstance(package, str) or not package.strip():
            raise ValueError(f"UAD entry #{index} has no package id")
        entries.append(entry)
    return entries


def download_uad_lists(
    url: str = UAD_SOURCE_URL, timeout: int = DOWNLOAD_TIMEOUT
) -> List[dict]:
    """Download and validate the UAD list from its upstream source."""
    request = urllib.request.Request(
        url, headers={"User-Agent": "Android-App-Manager"}
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        raw = response.read(MAX_UAD_BYTES + 1)
    if not raw:
        raise ValueError("empty server response")
    if len(raw) > MAX_UAD_BYTES:
        raise ValueError("UAD list is too large")
    try:
        data = json.loads(raw.decode("utf-8"))
    except UnicodeDecodeError as exc:
        raise ValueError("invalid UAD list encoding") from exc
    except json.JSONDecodeError as exc:
        raise ValueError(f"invalid JSON: {exc.msg}") from exc
    return parse_uad_entries(data)


def save_uad_lists(entries: List[dict], path: Optional[Path] = None) -> Path:
    """Atomically write the validated UAD entries to disk."""
    entries = parse_uad_entries(entries)
    target = Path(path) if path is not None else user_uad_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(
        prefix="uad-", suffix=".json", dir=str(target.parent)
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(entries, handle, ensure_ascii=False)
        os.replace(tmp_name, target)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise
    return target


class UADLoader:
    """Loads and manages UAD (Universal Android Debloater) lists"""

    def __init__(self):
        self.uad_info: Dict[str, dict] = {}
        self.source_path: Optional[Path] = None
        self._data_loaded = False

    def load_lists(self) -> bool:
        """
        Load UAD lists from the first valid JSON file found.

        A user-downloaded copy takes precedence over the bundled list.

        Returns:
            True if loaded successfully, False otherwise
        """
        here = Path(__file__).resolve()
        possible_paths = [
            user_uad_path(),                               # downloaded update
            here.parent / "uad_lists.json",                # next to the module
            here.parents[2] / "uad_lists.json",            # package root (installed layout)
            here.parents[3] / "uad_lists.json",            # repository root
            Path("data") / "uad_lists.json",
        ]

        for path in possible_paths:
            if path.exists() and self._load_from_file(path):
                return True

        logger.warning("No UAD lists found in any location")
        return False

    def _load_from_file(self, path: Path) -> bool:
        """
        Load UAD data from a specific file.

        Args:
            path: Path to JSON file

        Returns:
            True if loaded successfully, False otherwise
        """
        try:
            with open(path, "r", encoding="utf-8") as file:
                data = json.load(file)

            entries = parse_uad_entries(data)
            info: Dict[str, dict] = {}
            for entry in entries:
                info[entry["id"]] = entry

            self.uad_info = info
            self.source_path = path
            self._data_loaded = True
            logger.info(f"Loaded {len(self.uad_info)} UAD entries from {path}")
            return True

        except Exception as e:
            logger.error(f"Failed to load UAD lists from {path}: {e}")
            return False

    def update_from_source(
        self, url: str = UAD_SOURCE_URL, timeout: int = DOWNLOAD_TIMEOUT
    ) -> int:
        """
        Download the UAD list, save it for the user and reload the index.

        The existing data is kept intact when download, validation or saving fails.

        Returns:
            Number of unique packages in the updated list
        """
        entries = download_uad_lists(url, timeout)
        save_uad_lists(entries)
        if not self._load_from_file(user_uad_path()):
            raise RuntimeError("failed to load the updated UAD list")
        return len(self.uad_info)

    def get_app_info(self, package: str) -> Optional[dict]:
        """
        Get UAD information for a package.

        Args:
            package: Package name

        Returns:
            Dictionary with app info or None if not found
        """
        if not self._data_loaded:
            self.load_lists()

        return self.uad_info.get(package)

    def has_info(self, package: str) -> bool:
        """
        Check if UAD info exists for package.

        Args:
            package: Package name

        Returns:
            True if info exists
        """
        return self.get_app_info(package) is not None


class UADUpdateWorker(QThread):
    """Download the UAD list from its upstream source in the background."""

    succeeded = pyqtSignal(int)
    failed = pyqtSignal(str)

    def __init__(
        self,
        loader: UADLoader,
        url: str = UAD_SOURCE_URL,
        parent=None,
    ):
        super().__init__(parent)
        self.loader = loader
        self.url = url

    def run(self) -> None:
        try:
            count = self.loader.update_from_source(self.url)
        except Exception as exc:
            logger.warning("Failed to update UAD lists: %s", exc)
            self.failed.emit(str(exc))
        else:
            self.succeeded.emit(count)
