"""Модели операций (транзакций)."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from enum import StrEnum

from tax_core.money import ZERO


class TxType(StrEnum):
    """Тип операции после классификации."""

    BUY = "BUY"                # покупка крипты за фиат — приобретение
    SELL = "SELL"              # продажа крипты за фиат — выбытие (реализация)
    TRADE = "TRADE"            # крипта↔крипта (нормализуется в пару SELL+BUY)
    DEPOSIT = "DEPOSIT"        # ввод средств
    WITHDRAWAL = "WITHDRAWAL"  # вывод средств
    FEE = "FEE"                # комиссия
    TRANSFER = "TRANSFER"      # перевод между своими кошельками — НЕ доход
    MINING = "MINING"          # доход от майнинга (натуральная форма)
    STAKING = "STAKING"        # доход от стейкинга
    AIRDROP = "AIRDROP"        # airdrop
    P2P = "P2P"                # p2p-сделка (выбытие)


#: Типы, формирующие приобретение актива (пополняют лоты).
ACQUISITION_TYPES = frozenset(
    {TxType.BUY, TxType.MINING, TxType.STAKING, TxType.AIRDROP}
)
#: Типы, формирующие выбытие актива (реализация).
DISPOSAL_TYPES = frozenset({TxType.SELL, TxType.P2P})


@dataclass(frozen=True)
class NormalizedTx:
    """Нормализованная операция: уже классифицирована и оценена в рублях.

    Для TRADE (крипта↔крипта) на этапе нормализации операцию разбивают на пару
    SELL+BUY с равной рублёвой оценкой, поэтому здесь модель — по одному активу.
    """

    ts: datetime
    type: TxType
    asset: str               # тикер актива, напр. "BTC"
    amount: Decimal          # количество актива (> 0)
    rub_value: Decimal       # рыночная оценка операции в рублях на дату ts
    fee_rub: Decimal = ZERO  # комиссия в рублях
    rate_source: str = ""    # источник курса/котировки (для трассировки)
    external_id: str = ""    # id из источника (для дедупликации)
