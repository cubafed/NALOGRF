"""Налоговые правила 2024 года (до вступления в силу профильного регулирования
крипты с 2025 г.).

Доход облагался по общей шкале НДФЛ резидента: 13% до 5 млн ₽ и 15% с
превышения. Упрощённая модель — см. docs/ROADMAP.md, «Риски».
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from tax_core.money import ZERO, D, round_tax


@dataclass(frozen=True)
class Rules2024:
    """Ставки и пороги НДФЛ за 2024 год."""

    year: int = 2024
    threshold_rub: Decimal = D("5000000")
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


RULES = Rules2024()
