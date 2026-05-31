"""Базовый протокол налоговых правил и реестр по годам."""
from __future__ import annotations

from decimal import Decimal
from typing import Protocol


class TaxRules(Protocol):
    """Набор правил НДФЛ по операциям с криптой для конкретного года."""

    year: int

    def compute_tax(self, base_rub: Decimal, used_threshold_rub: Decimal) -> Decimal:
        """Исчислить налог с базы `base_rub`.

        `used_threshold_rub` — сколько порога 13%-ставки уже занято прочими
        доходами той же группы баз (напр. из справки о доходах / «2-НДФЛ»).
        """
        ...


def get_rules(year: int) -> TaxRules:
    """Вернуть правила для налогового года.

    Поднимает ValueError, если правила года не заведены: расчёт по «похожему»
    году молча запрещён намеренно — закон меняется.
    """
    from tax_core.rules import y2024, y2025

    registry: dict[int, TaxRules] = {
        2024: y2024.RULES,
        2025: y2025.RULES,
    }
    try:
        return registry[year]
    except KeyError as exc:
        raise ValueError(f"налоговые правила для {year} года не заведены") from exc
