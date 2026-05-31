"""FIFO-учёт лотов (cost-basis).

Раздельный учёт по активам. При выбытии списываются самые ранние лоты. Если
приобретений не хватает (нет подтверждённой стоимости части выбытия), стоимость
недостающего количества считается нулевой и фиксируется предупреждение —
консервативный для налогоплательщика сценарий (налог с полной выручки по
непокрытой части).
"""
from __future__ import annotations

from collections import defaultdict, deque
from datetime import datetime
from decimal import Decimal

from tax_core.models.lot import ConsumedLot, DisposalResult, Lot
from tax_core.money import ZERO


class FifoLedger:
    """Книга лотов по методу FIFO."""

    def __init__(self) -> None:
        self._lots: dict[str, deque[Lot]] = defaultdict(deque)

    def acquire(
        self, asset: str, amount: Decimal, cost_rub: Decimal, at: datetime
    ) -> Lot:
        """Зарегистрировать приобретение актива (новый лот в конец очереди)."""
        if amount <= 0:
            raise ValueError(f"количество приобретения должно быть > 0, получено {amount}")
        lot = Lot(asset=asset, amount=amount, cost_rub=cost_rub, acquired_at=at)
        self._lots[asset].append(lot)
        return lot

    def dispose(
        self,
        asset: str,
        amount: Decimal,
        proceeds_rub: Decimal,
        at: datetime,
        fee_rub: Decimal = ZERO,
    ) -> DisposalResult:
        """Списать выбытие актива по FIFO и вернуть результат с трассировкой."""
        if amount <= 0:
            raise ValueError(f"количество выбытия должно быть > 0, получено {amount}")

        remaining = amount
        cost_total = ZERO
        consumed: list[ConsumedLot] = []
        warnings: list[str] = []
        queue = self._lots[asset]

        while remaining > 0 and queue:
            lot = queue[0]
            take = min(remaining, lot.amount)
            # Целиком списываемый лот берём по его остаточной стоимости —
            # без деления, чтобы не накапливать ошибку округления.
            taken_cost = lot.cost_rub if take == lot.amount else lot.unit_cost * take
            consumed.append(
                ConsumedLot(acquired_at=lot.acquired_at, amount=take, cost_rub=taken_cost)
            )
            cost_total += taken_cost
            lot.amount -= take
            lot.cost_rub -= taken_cost
            remaining -= take
            if lot.amount <= 0:
                queue.popleft()

        if remaining > 0:
            warnings.append(
                f"недостаточно лотов {asset}: {remaining} без подтверждённой "
                f"стоимости (учтены как нулевые)"
            )

        return DisposalResult(
            asset=asset,
            ts=at,
            amount=amount,
            proceeds_rub=proceeds_rub,
            cost_rub=cost_total,
            fee_rub=fee_rub,
            consumed=tuple(consumed),
            warnings=tuple(warnings),
        )

    def remaining_lots(self) -> list[Lot]:
        """Непроданные остатки по всем активам (переходят на следующий год)."""
        out: list[Lot] = []
        for queue in self._lots.values():
            out.extend(queue)
        return out
