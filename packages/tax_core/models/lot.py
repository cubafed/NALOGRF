"""Лоты приобретения и результат выбытия (для cost-basis)."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal


@dataclass
class Lot:
    """Лот приобретения актива. Изменяемый: количество убывает при списании."""

    asset: str
    amount: Decimal       # оставшееся количество в лоте
    cost_rub: Decimal     # стоимость ОСТАВШЕГОСЯ количества (руб.)
    acquired_at: datetime

    @property
    def unit_cost(self) -> Decimal:
        """Стоимость единицы актива в лоте."""
        return self.cost_rub / self.amount


@dataclass(frozen=True)
class ConsumedLot:
    """След списания части лота (для трассировки расчёта)."""

    acquired_at: datetime
    amount: Decimal
    cost_rub: Decimal


@dataclass(frozen=True)
class DisposalResult:
    """Результат одного выбытия (реализации) актива."""

    asset: str
    ts: datetime
    amount: Decimal
    proceeds_rub: Decimal              # доход от выбытия (оценка в руб.)
    cost_rub: Decimal                  # списанная стоимость по методу учёта
    fee_rub: Decimal                   # комиссия
    consumed: tuple[ConsumedLot, ...]  # какие лоты и сколько списано
    warnings: tuple[str, ...] = ()

    @property
    def gain_rub(self) -> Decimal:
        """Финансовый результат выбытия: доход − стоимость − комиссия."""
        return self.proceeds_rub - self.cost_rub - self.fee_rub
