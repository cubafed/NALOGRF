"""Налоговые правила 2025 года для операций с криптовалютой.

Крипта относится к отдельной группе налоговых баз (как ценные бумаги): ставка
13% до 2,4 млн ₽ совокупной базы и 15% с превышения. Полная прогрессия до 22%
(для основной базы) к этой группе НЕ применяется.

ВНИМАНИЕ: упрощённая модель. Взаимодействие порога с другими базами группы
требует проверки у налогового специалиста (см. docs/ROADMAP.md, «Риски»).
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from tax_core.money import ZERO, D, round_tax


@dataclass(frozen=True)
class Rules2025:
    """Ставки и пороги НДФЛ по крипте за 2025 год."""

    year: int = 2025
    threshold_rub: Decimal = D("2400000")
    rate_low: Decimal = D("0.13")
    rate_high: Decimal = D("0.15")

    def compute_tax(
        self, base_rub: Decimal, used_threshold_rub: Decimal = ZERO
    ) -> Decimal:
        if base_rub <= 0:
            return ZERO
        remaining_low = self.threshold_rub - used_threshold_rub
        if remaining_low < 0:
            remaining_low = ZERO
        low_part = min(base_rub, remaining_low)
        high_part = base_rub - low_part
        tax = low_part * self.rate_low + high_part * self.rate_high
        return round_tax(tax)


RULES = Rules2025()
