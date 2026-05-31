"""Общие утилиты для CSV-парсеров."""
from __future__ import annotations

import csv
import io
from datetime import datetime
from decimal import Decimal

from tax_core.money import ZERO, D


def _clean(value: str) -> str:
    return value.strip().strip('"').replace(",", "").replace("\u00a0", "").strip()


def _dec(value: str, default: Decimal = ZERO) -> Decimal:
    cleaned = _clean(value)
    if not cleaned or cleaned in ("-", "N/A", "null"):
        return default
    try:
        return D(cleaned)
    except Exception:
        return default


def _parse_dt(value: str, fmt: str) -> datetime:
    return datetime.strptime(_clean(value), fmt)


def open_csv(content: str | bytes) -> list[dict[str, str]]:
    """Открыть CSV из строки/байт в список словарей."""
    if isinstance(content, bytes):
        content = content.decode("utf-8-sig")
    reader = csv.DictReader(io.StringIO(content))
    return [row for row in reader]


def pick(row: dict[str, str], *keys: str, default: str = "") -> str:
    """Взять первое найденное поле из строки CSV."""
    for key in keys:
        val = row.get(key, "").strip()
        if val:
            return val
    return default
