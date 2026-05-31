"""Парсер Transaction History CSV с OKX.

Формат: OKX → Assets → Bills → Export.
Колонки: Time, Type, Currency, Amount, Fee, OrderId
"""
from __future__ import annotations

from tax_core.importers._base import _dec, _parse_dt, open_csv, pick
from tax_core.models.raw import RawTransaction
from tax_core.models.transaction import TxType
from tax_core.money import ZERO

_DT_FMT = "%Y-%m-%d %H:%M:%S"
_DT_FMT_ALT = "%d/%m/%Y %H:%M"

_OP_MAP: dict[str, TxType] = {
    "buy": TxType.BUY,
    "sell": TxType.SELL,
    "trade": TxType.TRADE,
    "convert": TxType.TRADE,
    "deposit": TxType.DEPOSIT,
    "withdrawal": TxType.WITHDRAWAL,
    "withdraw": TxType.WITHDRAWAL,
    "transfer": TxType.TRANSFER,
    "savings": TxType.STAKING,
    "staking": TxType.STAKING,
    "earn": TxType.STAKING,
    "airdrop": TxType.AIRDROP,
    "mining": TxType.MINING,
    "fee": TxType.FEE,
    "commission": TxType.FEE,
    "p2p": TxType.P2P,
}


def _classify(raw_type: str) -> TxType:
    for key, val in _OP_MAP.items():
        if key in raw_type.lower():
            return val
    return TxType.DEPOSIT


def parse_okx_csv(content: str | bytes, *, source: str = "okx") -> list[RawTransaction]:
    """Разобрать OKX Transaction History CSV."""
    rows = open_csv(content)
    result: list[RawTransaction] = []

    for row in rows:
        raw_time = pick(row, "Time", "Date", "time", "date")
        raw_type = pick(row, "Type", "Bill Type", "type")
        raw_cur = pick(row, "Currency", "Asset", "Coin", "currency")
        raw_amount = pick(row, "Amount", "Qty", "amount")
        raw_fee = pick(row, "Fee", "Trading fee", "fee")
        raw_fee_cur = pick(row, "Fee Currency", "Fee Asset", raw_cur)
        order_id = pick(row, "OrderId", "Order ID", "OrderID", "ID")

        if not raw_time or not raw_cur:
            continue

        try:
            ts = _parse_dt(raw_time, _DT_FMT)
        except ValueError:
            try:
                ts = _parse_dt(raw_time, _DT_FMT_ALT)
            except ValueError:
                continue

        tx_type = _classify(raw_type)
        amount = abs(_dec(raw_amount))
        if amount == ZERO:
            continue

        fee_amount = _dec(raw_fee) if raw_fee else None
        fee_asset = raw_fee_cur.upper() if raw_fee_cur and fee_amount else None

        external_id = order_id or f"okx:{raw_time}:{raw_type}:{raw_cur}:{raw_amount}"

        result.append(
            RawTransaction(
                ts=ts,
                type=tx_type,
                asset=raw_cur.upper(),
                amount=amount,
                fee_amount=fee_amount,
                fee_asset=fee_asset,
                external_id=external_id,
                source=source,
            )
        )

    return result
