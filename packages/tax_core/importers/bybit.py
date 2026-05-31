"""Парсер Transaction Log CSV с Bybit.

Формат: Bybit → Assets → Transaction Log → Export CSV.
Колонки: Date, Type, Asset, Amount, Fee, Fee Currency, Transaction ID, Order ID
"""
from __future__ import annotations

from tax_core.importers._base import _dec, _parse_dt, open_csv, pick
from tax_core.models.raw import RawTransaction
from tax_core.models.transaction import TxType
from tax_core.money import ZERO

_DT_FMT = "%Y-%m-%d %H:%M:%S"

_OP_MAP: dict[str, TxType] = {
    "trade": TxType.SELL,          # Bybit не различает buy/sell без доп. контекста
    "buy": TxType.BUY,
    "sell": TxType.SELL,
    "deposit": TxType.DEPOSIT,
    "withdraw": TxType.WITHDRAWAL,
    "transfer": TxType.TRANSFER,
    "interest": TxType.STAKING,
    "staking": TxType.STAKING,
    "airdrop": TxType.AIRDROP,
    "mining": TxType.MINING,
    "commission": TxType.FEE,
    "fee": TxType.FEE,
    "p2p transfer": TxType.P2P,
    "convert": TxType.TRADE,
}


def _classify(raw_type: str) -> TxType:
    return _OP_MAP.get(raw_type.lower().strip(), TxType.DEPOSIT)


def parse_bybit_csv(content: str | bytes, *, source: str = "bybit") -> list[RawTransaction]:
    """Разобрать Bybit Transaction Log CSV."""
    rows = open_csv(content)
    result: list[RawTransaction] = []

    for row in rows:
        raw_time = pick(row, "Date", "Time", "date", "time")
        raw_type = pick(row, "Type", "type")
        raw_asset = pick(row, "Asset", "Currency", "Coin", "coin")
        raw_amount = pick(row, "Amount", "Qty", "amount")
        raw_fee = pick(row, "Fee", "fee")
        raw_fee_cur = pick(row, "Fee Currency", "Fee Asset", raw_asset)
        tx_id = pick(row, "Transaction ID", "TxID", "Order ID")

        if not raw_time or not raw_asset:
            continue

        try:
            ts = _parse_dt(raw_time, _DT_FMT)
        except ValueError:
            try:
                ts = _parse_dt(raw_time, "%d/%m/%Y %H:%M:%S")
            except ValueError:
                continue

        tx_type = _classify(raw_type)
        amount = abs(_dec(raw_amount))
        if amount == ZERO:
            continue

        fee_amount = _dec(raw_fee) if raw_fee else None
        fee_asset = raw_fee_cur.upper() if raw_fee_cur and fee_amount else None

        external_id = tx_id or f"bybit:{raw_time}:{raw_type}:{raw_asset}:{raw_amount}"

        result.append(
            RawTransaction(
                ts=ts,
                type=tx_type,
                asset=raw_asset.upper(),
                amount=amount,
                fee_amount=fee_amount,
                fee_asset=fee_asset,
                external_id=external_id,
                source=source,
            )
        )

    return result
