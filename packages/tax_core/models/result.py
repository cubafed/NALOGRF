"""Агрегированный результат за налоговый год."""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from tax_core.models.lot import DisposalResult, Lot


@dataclass(frozen=True)
class YearResult:
    """Итог расчёта НДФЛ по крипте за налоговый период."""

    year: int
    proceeds_rub: Decimal          # суммарный доход от выбытий
    cost_rub: Decimal              # суммарная списанная стоимость
    fees_rub: Decimal              # суммарные комиссии
    financial_result_rub: Decimal  # proceeds − cost − fees (может быть < 0)
    tax_base_rub: Decimal          # база = max(0, financial_result)
    tax_rub: Decimal               # исчисленный налог
    disposals: tuple[DisposalResult, ...] = ()
    remaining_lots: tuple[Lot, ...] = ()  # остатки, переходящие на след. год
    warnings: tuple[str, ...] = ()
