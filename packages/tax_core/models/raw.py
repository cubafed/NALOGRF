"""Сырые операции из CSV/API до нормализации."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from tax_core.models.transaction import TxType


@dataclass(frozen=True)
class RawTransaction:
    """Запись из источника до оценки в рублях и классификации для расчёта."""

    ts: datetime
    type: TxType
    asset: str
    amount: Decimal
    counter_asset: str | None = None
    counter_amount: Decimal | None = None
    fiat_currency: str | None = None
    fiat_amount: Decimal | None = None
    fee_asset: str | None = None
    fee_amount: Decimal | None = None
    rub_value_override: Decimal | None = None
    rate_source_override: str | None = None
    external_id: str = ""
    source: str = ""
