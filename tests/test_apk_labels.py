"""Tests for APK label extraction (AXML manifest + resources.arsc)."""

import pathlib
import struct

from src.android_manager.core.apk_labels import (
    cache_key,
    extract_label_from_bytes,
    friendly_package_name,
    parse_axml_manifest,
    parse_resources_label,
    read_local_apk_label,
)

FIXTURE_APK = pathlib.Path(__file__).parent / "fixtures" / "espd-cert-installer.apk"


def _utf16_string_pool(strings):
    offsets = []
    data = b""
    for value in strings:
        offsets.append(len(data))
        encoded = value.encode("utf-16-le")
        data += struct.pack("<H", len(value)) + encoded + b"\x00\x00"
    strings_start = 28 + 4 * len(strings)
    offset_bytes = b"".join(struct.pack("<I", off) for off in offsets)
    chunk_size = strings_start + len(data)
    header = struct.pack(
        "<HHIIIIII", 0x0001, 28, chunk_size, len(strings), 0, 0, strings_start, 0
    )
    return header + offset_bytes + data


def _minimal_arsc(label: str, language: str = "ru") -> bytes:
    """Build a minimal resources.arsc resolving res id 0x7f010000 to ``label``."""
    global_pool = _utf16_string_pool([label])
    type_pool = _utf16_string_pool(["string"])
    key_pool = _utf16_string_pool(["app_name"])
    config = (
        struct.pack("<I", 56)
        + b"\x00" * 4
        + language[:2].encode("ascii").ljust(2, b"\x00")
        + b"\x00\x00"
        + b"\x00" * (56 - 12)
    )
    type_header_size = 76
    entries_start = type_header_size + 4
    entry = struct.pack("<HHI", 8, 0, 0) + struct.pack("<HBBI", 8, 0, 0x03, 0)
    type_chunk_size = entries_start + len(entry)
    type_chunk = (
        struct.pack("<HHI", 0x0201, type_header_size, type_chunk_size)
        + bytes([1, 0, 0, 0])  # type id 1, flags 0, reserved
        + struct.pack("<II", 1, entries_start)
        + config
        + struct.pack("<I", 0)  # entry offset
        + entry
    )
    pkg_header_size = 288
    pkg_body = type_pool + key_pool + type_chunk
    pkg_size = pkg_header_size + len(pkg_body)
    pkg = (
        struct.pack("<HHI", 0x0200, pkg_header_size, pkg_size)
        + struct.pack("<I", 0x7F)
        + b"\x00" * 256
        + struct.pack("<I", pkg_header_size)  # typeStrings
        + struct.pack("<I", 1)  # lastPublicType
        + struct.pack("<I", pkg_header_size + len(type_pool))  # keyStrings
        + struct.pack("<I", 1)  # lastPublicKey
        + struct.pack("<I", 0)  # typeIdOffset
        + pkg_body
    )
    table_size = 12 + len(global_pool) + len(pkg)
    return struct.pack("<HHII", 0x0002, 12, table_size, 1) + global_pool + pkg


def test_read_local_apk_label_from_fixture():
    assert FIXTURE_APK.exists()
    assert read_local_apk_label(str(FIXTURE_APK)) == "ЕСПД — доступ в интернет"


def test_parse_axml_manifest_fixture():
    import zipfile

    with zipfile.ZipFile(FIXTURE_APK) as archive:
        manifest = archive.read("AndroidManifest.xml")
    info = parse_axml_manifest(manifest)
    assert info["package"] == "ru.school.espdcert"
    assert info["label"] == "ЕСПД — доступ в интернет"


def test_parse_resources_label_synthetic_arsc():
    arsc = _minimal_arsc("My App", "ru")
    assert parse_resources_label(arsc, 0x7F010000, "ru") == "My App"
    assert parse_resources_label(arsc, 0x7F010000, "en") == "My App"
    assert parse_resources_label(arsc, 0x7F020000, "ru") is None


def test_extract_label_from_bytes_reference():
    manifest = (
        b"\x03\x00\x08\x00\x10\x00\x00\x00"  # minimal XML header (no elements)
    )
    assert extract_label_from_bytes(manifest, None, "ru") is None
    # Direct AXML parse path is covered by the fixture above.
    assert parse_axml_manifest(b"")["label"] is None


def test_friendly_package_name_and_cache_key():
    assert friendly_package_name("com.example.my_app") == "My app"
    assert friendly_package_name("com.spotify.music") == "Music"
    assert friendly_package_name("") == ""
    assert cache_key("com.example", "/data/app/base.apk", "RU") == (
        "com.example|/data/app/base.apk|ru"
    )
