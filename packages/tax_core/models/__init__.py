"""Доменные модели ядра расчёта."""
from __future__ import annotations

from tax_core.models.lot import ConsumedLot, DisposalResult, Lot
from tax_core.models.result import YearResult
from tax_core.models.transaction import (
    ACQUISITION_TYPES,
    DISPOSAL_TYPES,
    NormalizedTx,
    TxType,
)

__all__ = [
    "TxType",
    "NormalizedTx",
    "ACQUISITION_TYPES",
    "DISPOSAL_TYPES",
    "Lot",
    "ConsumedLot",
    "DisposalResult",
    "YearResult",
]
