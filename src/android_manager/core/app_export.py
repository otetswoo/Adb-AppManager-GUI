"""Export installed packages into text formats suitable for external analysis."""

from __future__ import annotations

import csv
import io
import json
from datetime import datetime
from pathlib import Path
from typing import Iterable, Optional

from ..utils.constants import STATUS_DISABLED, STATUS_ENABLED, TYPE_SYSTEM, TYPE_USER

EXPORT_SCHEMA = "android-app-manager.packages/1"
DESCRIPTION_HEADER = "\n\n## Описания UAD\n\n"


def _uad_record(uad_loader, package: str) -> dict:
    if uad_loader is None:
        return {}
    info = uad_loader.get_app_info(package)
    if not info:
        return {}
    return {
        "list": info.get("list", ""),
        "removal": info.get("removal", ""),
        "description": (info.get("description") or "").strip(),
    }


def build_export_payload(
    packages: Iterable,
    uad_loader=None,
    serial: str = "",
    device_info: str = "",
    exported_at: Optional[str] = None,
) -> dict:
    """Build the structured representation of the installed package list."""
    packages = list(packages)
    timestamp = exported_at or datetime.now().astimezone().isoformat(timespec="seconds")
    items = []
    summary = {
        "total": len(packages),
        "system": 0,
        "user": 0,
        "enabled": 0,
        "disabled": 0,
        "with_uad": 0,
    }
    for pkg in packages:
        uad = _uad_record(uad_loader, pkg.package)
        item = {
            "package": pkg.package,
            "label": pkg.label or "",
            "type": pkg.app_type,
            "status": pkg.status,
            "path": pkg.path or "",
        }
        if uad:
            item["uad"] = uad
            summary["with_uad"] += 1
        items.append(item)
        if pkg.app_type == TYPE_SYSTEM:
            summary["system"] += 1
        elif pkg.app_type == TYPE_USER:
            summary["user"] += 1
        if pkg.status == STATUS_ENABLED:
            summary["enabled"] += 1
        elif pkg.status == STATUS_DISABLED:
            summary["disabled"] += 1
    return {
        "schema": EXPORT_SCHEMA,
        "exported_at": timestamp,
        "device": {"serial": serial or "", "info": device_info or ""},
        "summary": summary,
        "packages": items,
    }


def render_json(payload: dict) -> str:
    return json.dumps(payload, ensure_ascii=False, indent=2) + "\n"


def render_csv(payload: dict) -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(
        [
            "package",
            "label",
            "type",
            "status",
            "path",
            "uad_list",
            "uad_removal",
            "uad_description",
        ]
    )
    for item in payload["packages"]:
        uad = item.get("uad") or {}
        writer.writerow(
            [
                item["package"],
                item["label"],
                item["type"],
                item["status"],
                item["path"],
                uad.get("list", ""),
                uad.get("removal", ""),
                uad.get("description", ""),
            ]
        )
    return buffer.getvalue()


def _md_cell(value: str) -> str:
    text = " ".join((value or "").split())
    return text.replace("|", "\\|")


def render_markdown(payload: dict) -> str:
    device = payload["device"]
    summary = payload["summary"]
    lines = [
        "# Список приложений Android",
        "",
        f"- Устройство: {device.get('info') or '—'}",
        f"- Серийный номер: {device.get('serial') or '—'}",
        f"- Дата экспорта: {payload['exported_at']}",
        f"- Всего пакетов: {summary['total']}",
        f"- Системных: {summary['system']}, пользовательских: {summary['user']}",
        f"- Включённых: {summary['enabled']}, отключённых: {summary['disabled']}",
        f"- С описанием UAD: {summary['with_uad']}",
        "",
        "## Пакеты",
        "",
        "| Пакет | Название | Тип | Статус | UAD | Рекомендация | Путь |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    descriptions = []
    for item in payload["packages"]:
        uad = item.get("uad") or {}
        lines.append(
            "| "
            + " | ".join(
                [
                    _md_cell(item["package"]),
                    _md_cell(item["label"]),
                    _md_cell(item["type"]),
                    _md_cell(item["status"]),
                    _md_cell(uad.get("list", "")),
                    _md_cell(uad.get("removal", "")),
                    _md_cell(item["path"]),
                ]
            )
            + " |"
        )
        if uad.get("description"):
            title = f"`{item['package']}`"
            if item["label"]:
                title += f" — {item['label']}"
            descriptions.append(
                f"### {title}\n\n"
                f"- Список: {uad.get('list') or '—'}\n"
                f"- Рекомендация: {uad.get('removal') or '—'}\n\n"
                f"{uad['description']}\n"
            )
    text = "\n".join(lines) + "\n"
    if descriptions:
        text += DESCRIPTION_HEADER + "\n".join(descriptions)
    return text


def render_export(payload: dict, fmt: str) -> str:
    fmt = (fmt or "").lower().lstrip(".")
    if fmt == "json":
        return render_json(payload)
    if fmt == "csv":
        return render_csv(payload)
    return render_markdown(payload)


def format_for_path(path: str) -> str:
    suffix = Path(path).suffix.lower().lstrip(".")
    if suffix == "json":
        return "json"
    if suffix == "csv":
        return "csv"
    return "md"


def export_package_list(
    path: str,
    packages: Iterable,
    uad_loader=None,
    serial: str = "",
    device_info: str = "",
    exported_at: Optional[str] = None,
) -> Path:
    """Write the package list to ``path``; the format follows the extension."""
    payload = build_export_payload(
        packages,
        uad_loader=uad_loader,
        serial=serial,
        device_info=device_info,
        exported_at=exported_at,
    )
    text = render_export(payload, format_for_path(path))
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")
    return target
