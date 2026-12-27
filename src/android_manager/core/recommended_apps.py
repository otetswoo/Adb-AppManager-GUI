"""Curated recommended apps: catalog, release asset selection and installer worker."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from PyQt5.QtCore import QThread, pyqtSignal

from .adb_controller import adb_binary


@dataclass(frozen=True)
class RecommendedApp:
    id: str
    title_ru: str
    title_en: str
    desc_ru: str
    desc_en: str
    source_url: str
    categories: tuple
    repo: str = ""
    release_tag_contains: str = ""
    direct_url: str = ""

    def title(self, lang: str) -> str:
        return self.title_ru if lang == "ru" else self.title_en

    def description(self, lang: str) -> str:
        return self.desc_ru if lang == "ru" else self.desc_en

    @property
    def icon_path(self) -> str:
        base = Path(__file__).resolve().parent.parent / "ui" / "icons" / "recommended"
        return str(base / f"{self.id}.png")


RECOMMENDED_APPS = (
    RecommendedApp(
        "document_scanner",
        "Document Scanner",
        "Document Scanner",
        "Сканирование документов в PDF и изображения",
        "Scan documents to PDF and images",
        "https://github.com/ossappscollective/OSS-DocumentScanner",
        ("phone",),
        repo="ossappscollective/OSS-DocumentScanner",
        release_tag_contains="documentscanner/android",
    ),
    RecommendedApp(
        "mpvex",
        "mpvEx",
        "mpvEx",
        "Медиаплеер для Android на базе mpv",
        "Media player for Android based on mpv",
        "https://github.com/marlboro-advance/mpvEx",
        ("phone",),
        repo="marlboro-advance/mpvEx",
    ),
    RecommendedApp(
        "luch",
        "Luch",
        "Luch",
        "Трансляция экрана и приёмник для Android TV",
        "Screen casting and receiver for Android TV",
        "https://github.com/Luch-stream/luch-android",
        ("phone", "tv"),
        repo="Luch-stream/luch-android",
    ),
    RecommendedApp(
        "yamusic",
        "Яндекс Музыка (yamusic-rs)",
        "Yandex Music (yamusic-rs)",
        "Неофициальный лёгкий клиент Яндекс Музыки",
        "Unofficial lightweight Yandex Music client",
        "https://github.com/SpolzerMod/yamusic-rs/releases",
        ("phone",),
        repo="SpolzerMod/yamusic-rs",
    ),
    RecommendedApp(
        "localsend",
        "LocalSend",
        "LocalSend",
        "Обмен файлами между устройствами без интернета",
        "Cross-platform file sharing without the internet",
        "https://github.com/localsend/localsend",
        ("phone", "tv"),
        repo="localsend/localsend",
    ),
    RecommendedApp(
        "urlcheck",
        "URLCheck",
        "URLCheck",
        "Проверка и очистка ссылок перед открытием",
        "Inspect and clean URLs before opening",
        "https://github.com/TrianguloY/URLCheck",
        ("phone",),
        repo="TrianguloY/URLCheck",
    ),
    RecommendedApp(
        "xiaomi_scanner",
        "Xiaomi AI Scanner",
        "Xiaomi AI Scanner",
        "Сканер документов и перевод от Xiaomi",
        "Document scanner and translation from Xiaomi",
        "https://github.com/zetvorg/Xiaomi-Ai-Scanner",
        ("phone",),
        repo="zetvorg/Xiaomi-Ai-Scanner",
    ),
    RecommendedApp(
        "apkupdater",
        "APKUpdater",
        "APKUpdater",
        "Поиск обновлений установленных приложений",
        "Find updates for installed apps",
        "https://github.com/DmitryN71/apkupdater",
        ("phone", "tv"),
        repo="DmitryN71/apkupdater",
    ),
    RecommendedApp(
        "nova",
        "Nova",
        "Nova",
        "Блокировка рекламы и трекеров на Android",
        "Ad and tracker blocking on Android",
        "https://github.com/confeden/Nova-Android",
        ("phone",),
        repo="confeden/Nova-Android",
    ),
    RecommendedApp(
        "stepsy",
        "Stepsy",
        "Stepsy",
        "Простой и лёгкий шагомер",
        "Simple and lightweight step counter",
        "https://github.com/nvllz/stepsy",
        ("phone",),
        repo="nvllz/stepsy",
    ),
    RecommendedApp(
        "solatv",
        "SolaTV",
        "SolaTV",
        "Лаунчер для Android TV и Google TV с IPTV",
        "Launcher for Android TV and Google TV with IPTV",
        "https://solatv.ru/",
        ("tv",),
        direct_url="https://solatv.ru/dl.php?place=install",
    ),
)

_APPS_BY_ID = {app.id: app for app in RECOMMENDED_APPS}


def apps_for_category(category: str):
    return [app for app in RECOMMENDED_APPS if category in app.categories]


def get_app(app_id: str) -> Optional[RecommendedApp]:
    return _APPS_BY_ID.get(app_id)


def _asset_arch(name: str) -> str:
    low = name.lower()
    if re.search(r"arm64|aarch64|arm64-v8a|arm64v8", low):
        return "arm64"
    if re.search(r"armeabi-v7a|arm32|armv7|arm32v7|v7a|armeabi", low):
        return "arm32"
    if re.search(r"x86_64|x64", low):
        return "x86_64"
    if re.search(r"(^|[^a-z0-9])x86([^a-z0-9_]|$)", low):
        return "x86"
    if "universal" in low:
        return "universal"
    return ""


def _normalize_abi(abi: str) -> str:
    low = (abi or "").strip().lower()
    if "arm64" in low or "aarch64" in low:
        return "arm64"
    if low.startswith("armeabi") or "armv7" in low or low.startswith("arm"):
        return "arm32"
    if low.startswith("x86_64") or low == "x64":
        return "x86_64"
    if low.startswith("x86"):
        return "x86"
    return ""


def choose_apk_asset(assets: list, abi: str = "") -> dict:
    """Pick the best APK asset for the device ABI."""
    device_arch = _normalize_abi(abi)
    candidates = []
    for asset in assets:
        name = str(asset.get("name", ""))
        if not name.lower().endswith(".apk"):
            continue
        low = name.lower()
        arch = _asset_arch(name)
        if arch and arch != "universal" and device_arch and arch != device_arch:
            continue
        score = 0
        if arch == device_arch and device_arch:
            score += 120
        elif arch == "universal":
            score += 40
        elif not arch:
            score += 50
        if "debug" in low:
            score -= 100
        if "google-play" in low or "playstore" in low:
            score -= 15
        if "fdroid" in low or "f-droid" in low:
            score -= 1
        if "release" in low:
            score += 10
        score -= len(name) // 20
        candidates.append((score, len(name), name, asset))
    if not candidates:
        if assets:
            raise RuntimeError("no compatible APK for this device architecture")
        raise RuntimeError("no APK assets found")
    candidates.sort(key=lambda item: (-item[0], item[1], item[2]))
    return candidates[0][3]


def _api_headers() -> dict:
    headers = {
        "User-Agent": "Android-App-Manager",
        "Accept": "application/vnd.github+json",
    }
    token = os.environ.get("GITHUB_TOKEN", "").strip()
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def _api_get(url: str, timeout: int = 25):
    req = urllib.request.Request(url, headers=_api_headers())
    with urllib.request.urlopen(req, timeout=timeout) as response:
        return json.load(response)


def _github_assets(app: RecommendedApp) -> list:
    base = f"https://api.github.com/repos/{app.repo}/releases"
    if app.release_tag_contains:
        releases = _api_get(f"{base}?per_page=40")
        if not isinstance(releases, list):
            raise RuntimeError("GitHub API returned an unexpected response")
        for release in releases:
            if release.get("draft"):
                continue
            tag = release.get("tag_name", "")
            if app.release_tag_contains in tag:
                assets = release.get("assets", [])
                if any(str(a.get("name", "")).lower().endswith(".apk") for a in assets):
                    return assets
        raise RuntimeError("no Android release with APK found")
    try:
        release = _api_get(f"{base}/latest")
    except urllib.error.HTTPError:
        release = None
    if not isinstance(release, dict) or "assets" not in release:
        releases = _api_get(f"{base}?per_page=10")
        release = None
        if isinstance(releases, list):
            for candidate in releases:
                if not candidate.get("draft") and candidate.get("assets"):
                    release = candidate
                    break
    if not isinstance(release, dict):
        raise RuntimeError("no published releases found")
    return release.get("assets", [])


def resolve_download(app: RecommendedApp, abi: str = "") -> tuple:
    """Return (download_url, filename_hint, expected_size) for an app."""
    if app.direct_url:
        return app.direct_url, f"{app.id}.apk", 0
    assets = _github_assets(app)
    asset = choose_apk_asset(assets, abi)
    return (
        asset.get("browser_download_url", ""),
        asset.get("name", f"{app.id}.apk"),
        int(asset.get("size", 0) or 0),
    )


def _detect_abi(adb: str, serial: str) -> str:
    for prop, split in (
        ("ro.product.cpu.abi", True),
        ("ro.product.cpu.abilist", False),
    ):
        try:
            result = subprocess.run(
                [adb, "-s", serial, "shell", "getprop", prop],
                capture_output=True,
                text=True,
                timeout=15,
            )
            value = (result.stdout or "").strip()
            if split and "," in value:
                value = value.split(",", 1)[0]
            if value:
                return value
        except Exception:
            continue
    return ""


class RecommendedInstallWorker(QThread):
    """Download one recommended APK and install it with adb."""

    stage = pyqtSignal(str)
    progress = pyqtSignal(int, int)
    succeeded = pyqtSignal(str)
    failed = pyqtSignal(str)

    def __init__(self, app: RecommendedApp, serial: str, parent=None):
        super().__init__(parent)
        self.app = app
        self.serial = serial
        self._tmp_dir: Optional[str] = None

    def run(self) -> None:
        try:
            adb = adb_binary()
            self.stage.emit("resolve")
            abi = _detect_abi(adb, self.serial)
            url, name_hint, expected = resolve_download(self.app, abi)
            if not url:
                raise RuntimeError("download URL not found")
            self._tmp_dir = tempfile.mkdtemp(prefix="adb-app-manager-rec-")
            target = Path(self._tmp_dir) / re.sub(r"[^A-Za-z0-9._-]+", "_", name_hint)
            if not str(target).lower().endswith(".apk"):
                target = target.with_suffix(".apk")
            self.stage.emit("download")
            self._download(url, target, expected)
            if target.stat().st_size < 1024:
                raise RuntimeError("downloaded APK is too small")
            with open(target, "rb") as fh:
                if fh.read(4) != b"PK\x03\x04":
                    raise RuntimeError("downloaded file is not an APK")
            apk_name = target.name
            self.stage.emit("install")
            proc = subprocess.run(
                [adb, "-s", self.serial, "install", "-r", str(target)],
                capture_output=True,
                text=True,
                timeout=300,
            )
            output = ((proc.stdout or "") + "\n" + (proc.stderr or "")).strip()
            if proc.returncode != 0 or "Success" not in output:
                raise RuntimeError(
                    output[-500:] or f"adb install failed (code {proc.returncode})"
                )
            self.succeeded.emit(apk_name)
        except Exception as exc:  # noqa: BLE001 - report any failure to UI
            self.failed.emit(str(exc))
        finally:
            if self._tmp_dir:
                shutil.rmtree(self._tmp_dir, ignore_errors=True)

    def _download(self, url: str, target: Path, expected: int) -> None:
        req = urllib.request.Request(url, headers={"User-Agent": "Android-App-Manager"})
        with urllib.request.urlopen(req, timeout=60) as response:
            total = expected or int(response.headers.get("Content-Length", 0) or 0)
            done = 0
            with open(target, "wb") as fh:
                while True:
                    chunk = response.read(65536)
                    if not chunk:
                        break
                    fh.write(chunk)
                    done += len(chunk)
                    self.progress.emit(done, total)
