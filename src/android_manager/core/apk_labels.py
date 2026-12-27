"""Read human-readable application labels from APK manifests.

Android does not expose application labels through ``pm list packages``.
This module extracts the ``android:label`` attribute from a binary
``AndroidManifest.xml`` and, when it is a resource reference, resolves it
through ``resources.arsc``. Files can be read locally (for tests) or from a
device over ADB (``unzip -p`` with a ``dd`` fallback for partial ZIP reads).
"""

import json
import os
import shlex
import shutil
import struct
import subprocess
import tempfile
import zlib
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from PyQt5.QtCore import QThread, pyqtSignal

from ..utils.validators import sanitize_device_id

ANDROID_LABEL_ATTR = 0x01010001

# Chunk types
CHUNK_STRING_POOL = 0x0001
CHUNK_TABLE = 0x0002
CHUNK_XML = 0x0003
CHUNK_XML_START_ELEMENT = 0x0102
CHUNK_XML_RESOURCE_MAP = 0x0180
CHUNK_TABLE_PACKAGE = 0x0200
CHUNK_TABLE_TYPE = 0x0201


def _u16(data: bytes, offset: int) -> int:
    return struct.unpack_from("<H", data, offset)[0]


def _u32(data: bytes, offset: int) -> int:
    return struct.unpack_from("<I", data, offset)[0]


def _read_leb128(data: bytes, offset: int) -> Tuple[int, int]:
    result = 0
    shift = 0
    while offset < len(data) and shift < 35:
        byte = data[offset]
        offset += 1
        result |= (byte & 0x7F) << shift
        if not byte & 0x80:
            break
        shift += 7
    return result, offset


class StringPool:
    """Lazy ResStringPool reader: strings are decoded on demand."""

    def __init__(self, data: bytes, start: int):
        self.data = data
        self.start = start
        self.valid = False
        self.count = 0
        self.is_utf8 = False
        self.offsets_pos = start + 28
        self.base = start
        self._cache: Dict[int, str] = {}
        if start + 28 > len(data):
            return
        chunk_type, header_size, _chunk_size = struct.unpack_from("<HHI", data, start)
        if chunk_type != CHUNK_STRING_POOL:
            return
        self.count = _u32(data, start + 8)
        flags = _u32(data, start + 16)
        strings_start = _u32(data, start + 20)
        self.is_utf8 = bool(flags & 0x100)
        self.offsets_pos = start + header_size
        self.base = start + strings_start
        self.valid = True

    def __len__(self) -> int:
        return self.count

    def get(self, index: int) -> str:
        if not self.valid or index < 0 or index >= self.count:
            return ""
        if index in self._cache:
            return self._cache[index]
        try:
            offset_pos = self.offsets_pos + index * 4
            if offset_pos + 4 > len(self.data):
                return ""
            offset = _u32(self.data, offset_pos)
            pos = self.base + offset
            if self.is_utf8:
                _char_len, pos = _read_leb128(self.data, pos)
                byte_len, pos = _read_leb128(self.data, pos)
                value_end = pos + byte_len
                value = self.data[pos:value_end].decode("utf-8", errors="replace")
            else:
                if pos + 2 > len(self.data):
                    return ""
                char_len = _u16(self.data, pos)
                pos += 2
                if char_len & 0x8000:
                    high = _u16(self.data, pos)
                    pos += 2
                    char_len = ((char_len & 0x7FFF) << 16) | high
                value_end = pos + char_len * 2
                value = self.data[pos:value_end].decode("utf-16-le", errors="replace")
        except Exception:
            value = ""
        self._cache[index] = value
        return value


def parse_string_pool(data: bytes, start: int) -> List[str]:
    """Parse a ResStringPool chunk starting at ``start``."""
    pool = StringPool(data, start)
    return [pool.get(i) for i in range(len(pool))]


def parse_axml_manifest(data: bytes) -> Dict[str, object]:
    """Return ``label`` (literal or None), ``label_ref`` (int or None), ``package``."""
    result: Dict[str, object] = {"label": None, "label_ref": None, "package": None}
    if not data or len(data) < 8:
        return result
    ctype, _hsize, _csize = struct.unpack_from("<HHI", data, 0)
    if ctype != CHUNK_XML:
        return result
    strings: Optional[StringPool] = None
    res_map: List[int] = []
    pos = 8

    def sget(index: int) -> str:
        return strings.get(index) if strings is not None else ""

    while pos + 8 <= len(data):
        ctype, hsize, csize = struct.unpack_from("<HHI", data, pos)
        if csize < 8:
            break
        if ctype == CHUNK_STRING_POOL:
            strings = StringPool(data, pos)
        elif ctype == CHUNK_XML_RESOURCE_MAP:
            count = max(0, (csize - hsize) // 4)
            res_map = [_u32(data, pos + hsize + i * 4) for i in range(count)]
        elif ctype == CHUNK_XML_START_ELEMENT:
            ext = pos + hsize
            if ext + 20 <= len(data):
                _ns, name_idx, attr_start, attr_size, attr_count, _id, _cls, _style = (
                    struct.unpack_from("<IIHHHHHH", data, ext)
                )
                elem_name = sget(name_idx)
                attrs_pos = ext + attr_start
                for i in range(attr_count):
                    apos = attrs_pos + i * attr_size
                    if apos + 20 > len(data):
                        break
                    _ans, a_name, a_raw, _a_size, _res0, a_type, a_data = (
                        struct.unpack_from("<IIIHBBI", data, apos)
                    )
                    attr_name = sget(a_name)
                    res_id = res_map[a_name] if 0 <= a_name < len(res_map) else 0
                    is_label = res_id == ANDROID_LABEL_ATTR or (
                        attr_name == "label"
                        and (res_id == 0 or res_id == ANDROID_LABEL_ATTR)
                    )
                    if elem_name == "manifest" and attr_name == "package":
                        if a_type == 0x03:
                            result["package"] = sget(a_data)
                        elif a_raw != 0xFFFFFFFF:
                            result["package"] = sget(a_raw)
                    if elem_name == "application" and is_label:
                        if a_type == 0x03:
                            result["label"] = sget(a_data)
                        elif a_raw != 0xFFFFFFFF:
                            result["label"] = sget(a_raw)
                        elif a_type == 0x01:
                            result["label_ref"] = a_data
        pos += csize
        if ctype == CHUNK_XML_START_ELEMENT and result["label"]:
            # The application label was found; keep scanning only if needed.
            pass
    return result


def _config_language(arsc: bytes, config_pos: int) -> str:
    if config_pos + 12 > len(arsc):
        return ""
    lang_start = config_pos + 8
    lang_end = config_pos + 10
    raw = arsc[lang_start:lang_end]
    return raw.rstrip(b"\x00").decode("ascii", errors="ignore").lower()


def _config_density(arsc: bytes, config_pos: int) -> int:
    if config_pos + 16 > len(arsc):
        return 0
    return _u16(arsc, config_pos + 14)


def parse_resources_label(
    arsc: bytes, res_id: int, language: str = ""
) -> Optional[str]:
    """Resolve a string resource id from ``resources.arsc``."""
    if not arsc or len(arsc) < 12:
        return None
    ctype, hsize, _csize = struct.unpack_from("<HHI", arsc, 0)
    if ctype != CHUNK_TABLE:
        return None
    target_pkg = (res_id >> 24) & 0xFF
    target_type = (res_id >> 16) & 0xFF
    target_entry = res_id & 0xFFFF
    if target_type == 0:
        return None
    target_lang = (language or "").lower()[:2]

    global_strings: Optional[StringPool] = None
    packages: List[Tuple[int, int, int, int]] = []  # id, start, header_size, chunk_size
    pos = hsize
    while pos + 8 <= len(arsc):
        ctype, chsize, ccsize = struct.unpack_from("<HHI", arsc, pos)
        if ccsize < 8:
            break
        if ctype == CHUNK_STRING_POOL and global_strings is None:
            global_strings = StringPool(arsc, pos)
        elif ctype == CHUNK_TABLE_PACKAGE:
            pkg_id = _u32(arsc, pos + 8)
            packages.append((pkg_id, pos, chsize, ccsize))
        pos += ccsize

    best_value: Optional[str] = None
    best_priority = -1

    for pkg_id, pkg_pos, pkg_header, pkg_size in packages:
        if pkg_id != target_pkg:
            continue
        pos = pkg_pos + pkg_header
        end = pkg_pos + pkg_size
        while pos + 8 <= end:
            ctype, chsize, ccsize = struct.unpack_from("<HHI", arsc, pos)
            if ccsize < 8:
                break
            if ctype == CHUNK_TABLE_TYPE:
                type_id = arsc[pos + 8]
                flags = arsc[pos + 9]
                entry_count = _u32(arsc, pos + 12)
                entries_start = _u32(arsc, pos + 16)
                config_pos = pos + 20
                if type_id == target_type:
                    entry_offset = None
                    offsets_base = pos + chsize
                    if flags & 0x01:  # sparse entries
                        if entry_count and entry_count * 4 <= ccsize:
                            for i in range(entry_count):
                                epos = offsets_base + i * 4
                                if epos + 4 > len(arsc):
                                    break
                                idx, off = struct.unpack_from("<HH", arsc, epos)
                                if idx == target_entry:
                                    entry_offset = entries_start + off * 4
                                    break
                    elif flags & 0x02:  # 16-bit offsets
                        opos = offsets_base + target_entry * 2
                        if target_entry < entry_count and opos + 2 <= len(arsc):
                            off = _u16(arsc, opos)
                            if off != 0xFFFF:
                                entry_offset = entries_start + off * 4
                    else:
                        opos = offsets_base + target_entry * 4
                        if target_entry < entry_count and opos + 4 <= len(arsc):
                            off = _u32(arsc, opos)
                            if off != 0xFFFFFFFF:
                                entry_offset = entries_start + off
                    if entry_offset is not None:
                        epos = pos + entry_offset
                        if epos + 8 <= len(arsc):
                            e_size = _u16(arsc, epos)
                            e_flags = _u16(arsc, epos + 2)
                            if not (e_flags & 0x0001):  # not complex
                                vpos = epos + e_size
                                if vpos + 8 <= len(arsc):
                                    value_type = arsc[vpos + 3]
                                    value_data = _u32(arsc, vpos + 4)
                                    value = None
                                    if (
                                        value_type == 0x03
                                        and global_strings is not None
                                    ):
                                        value = global_strings.get(value_data)
                                    if value:
                                        lang = _config_language(arsc, config_pos)
                                        density = _config_density(arsc, config_pos)
                                        priority = 0
                                        if lang and lang == target_lang:
                                            priority = 3
                                        elif not lang:
                                            priority = 2
                                        elif not target_lang:
                                            priority = 2
                                        if density == 0 or priority == 3:
                                            priority += 0.1 if density == 0 else 0.0
                                        if priority > best_priority:
                                            best_priority = priority
                                            best_value = value
            pos += ccsize
    return best_value


def extract_label_from_bytes(
    manifest: bytes,
    resources: Optional[bytes] = None,
    language: str = "",
) -> Optional[str]:
    """Extract the application label from raw manifest/resources bytes."""
    info = parse_axml_manifest(manifest)
    label = info.get("label")
    if isinstance(label, str) and label.strip():
        return label.strip()
    ref = info.get("label_ref")
    if isinstance(ref, int) and resources:
        resolved = parse_resources_label(resources, ref, language)
        if resolved:
            return resolved.strip()
    return None


def read_local_apk_label(path: str, language: str = "") -> Optional[str]:
    """Read the application label from a local APK file."""
    import zipfile

    try:
        with zipfile.ZipFile(path) as archive:
            manifest = archive.read("AndroidManifest.xml")
            try:
                resources = archive.read("resources.arsc")
            except KeyError:
                resources = None
        return extract_label_from_bytes(manifest, resources, language)
    except Exception:
        return None


# -- reading from a device ------------------------------------------------


def _quote_remote(path: str) -> str:
    return shlex.quote(path)


def _read_remote_entry(adb: str, serial: str, remote_path: str, entry: str) -> bytes:
    """Read one ZIP entry from a device APK.

    Uses on-device ``unzip -p`` when available, otherwise extracts the entry
    with ``dd`` over a partial ZIP read (EOCD + central directory).
    """
    command = f"unzip -p {_quote_remote(remote_path)} {entry} 2>/dev/null"
    try:
        result = subprocess.run(
            [adb, "-s", serial, "exec-out", command],
            capture_output=True,
            timeout=30,
        )
        if result.returncode == 0 and result.stdout:
            return result.stdout
    except Exception:
        pass
    return _read_remote_entry_dd(adb, serial, remote_path, entry)


def _exec_out(adb: str, serial: str, command: str, timeout: int = 30) -> bytes:
    result = subprocess.run(
        [adb, "-s", serial, "exec-out", command],
        capture_output=True,
        timeout=timeout,
    )
    return result.stdout


def _read_remote_range(
    adb: str, serial: str, remote_path: str, offset: int, length: int
) -> bytes:
    if length <= 0:
        return b""
    command = f"dd if={_quote_remote(remote_path)} bs=1 skip={offset} count={length} 2>/dev/null"
    return _exec_out(adb, serial, command, timeout=60)


def _read_remote_entry_dd(adb: str, serial: str, remote_path: str, entry: str) -> bytes:
    try:
        stat_cmd = f"stat -c %s {_quote_remote(remote_path)} 2>/dev/null"
        size_text = (
            _exec_out(adb, serial, stat_cmd, timeout=15)
            .decode("ascii", "ignore")
            .strip()
        )
        size = int(size_text)
        if size <= 0:
            return b""
        tail_len = min(size, 65557)
        tail = _read_remote_range(adb, serial, remote_path, size - tail_len, tail_len)
        eocd = tail.rfind(b"PK\x05\x06")
        if eocd < 0 or eocd + 22 > len(tail):
            return b""
        cd_size = struct.unpack_from("<I", tail, eocd + 12)[0]
        cd_offset = struct.unpack_from("<I", tail, eocd + 16)[0]
        cd = _read_remote_range(adb, serial, remote_path, cd_offset, cd_size)
        pos = 0
        while pos + 46 <= len(cd):
            signature_end = pos + 4
            if cd[pos:signature_end] != b"PK\x01\x02":
                break
            method = struct.unpack_from("<H", cd, pos + 10)[0]
            comp_size = struct.unpack_from("<I", cd, pos + 20)[0]
            name_len, extra_len, comment_len = struct.unpack_from("<HHH", cd, pos + 28)
            local_offset = struct.unpack_from("<I", cd, pos + 42)[0]
            name_start = pos + 46
            name_end = name_start + name_len
            name = cd[name_start:name_end].decode("utf-8", "replace")
            if name == entry:
                local_header = _read_remote_range(
                    adb, serial, remote_path, local_offset, 30
                )
                if len(local_header) < 30:
                    return b""
                l_name_len, l_extra_len = struct.unpack_from("<HH", local_header, 26)
                data_start = local_offset + 30 + l_name_len + l_extra_len
                compressed = _read_remote_range(
                    adb, serial, remote_path, data_start, comp_size
                )
                if method == 0:
                    return compressed
                if method == 8:
                    return zlib.decompress(compressed, -15)
                return b""
            pos += 46 + name_len + extra_len + comment_len
    except Exception:
        return b""
    return b""


def resolve_remote_label(
    adb: str, serial: str, remote_path: str, language: str = ""
) -> Optional[str]:
    """Resolve the application label of an APK stored on the device."""
    try:
        manifest = _read_remote_entry(adb, serial, remote_path, "AndroidManifest.xml")
        if not manifest:
            return None
        info = parse_axml_manifest(manifest)
        label = info.get("label")
        if isinstance(label, str) and label.strip():
            return label.strip()
        ref = info.get("label_ref")
        if isinstance(ref, int):
            resources = _read_remote_entry(adb, serial, remote_path, "resources.arsc")
            resolved = parse_resources_label(resources, ref, language)
            if resolved:
                return resolved.strip()
    except Exception:
        return None
    return None


# -- cache and background worker -----------------------------------------


def friendly_package_name(package: str) -> str:
    """Fallback display name derived from a package name."""
    if not package:
        return ""
    tail = package.rstrip(".").split(".")[-1]
    return tail.replace("_", " ").strip().capitalize() or package


def label_cache_path() -> Path:
    base = os.environ.get("XDG_CACHE_HOME") or os.path.join(
        os.path.expanduser("~"), ".cache"
    )
    return Path(base) / "adb-app-manager" / "labels.json"


def load_label_cache() -> Dict[str, str]:
    try:
        with open(label_cache_path(), "r", encoding="utf-8") as handle:
            data = json.load(handle)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def save_label_cache(cache: Dict[str, str]) -> None:
    try:
        path = label_cache_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(
            prefix="labels-", suffix=".json", dir=str(path.parent)
        )
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(cache, handle, ensure_ascii=False)
        os.replace(tmp, path)
    except Exception:
        pass


def cache_key(package: str, remote_path: str, language: str) -> str:
    return f"{package}|{remote_path}|{(language or '')[:2].lower()}"


class LabelWorker(QThread):
    """Resolve application labels in the background."""

    label_ready = pyqtSignal(str, str)
    progress = pyqtSignal(int, int)
    completed = pyqtSignal()

    def __init__(
        self,
        serial: str,
        items: List[Tuple[str, str]],
        language: str = "",
        parent=None,
    ):
        super().__init__(parent)
        self.adb = shutil.which("adb") or "adb"
        self.serial = sanitize_device_id(serial) or ""
        self.items = list(items)
        self.language = language or ""
        self._cancelled = False

    def cancel(self) -> None:
        self._cancelled = True

    def run(self) -> None:
        cache = load_label_cache()
        total = len(self.items)
        done = 0
        try:
            for package, remote_path in self.items:
                if self._cancelled:
                    break
                key = cache_key(package, remote_path, self.language)
                label = cache.get(key)
                if not label:
                    label = resolve_remote_label(
                        self.adb, self.serial, remote_path, self.language
                    )
                    if label:
                        cache[key] = label
                if label:
                    self.label_ready.emit(package, label)
                done += 1
                self.progress.emit(done, total)
                if done % 10 == 0:
                    save_label_cache(cache)
        finally:
            save_label_cache(cache)
            self.completed.emit()
