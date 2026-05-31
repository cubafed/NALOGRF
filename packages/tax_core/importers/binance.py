"""Парсер Transaction History CSV с Binance.

Формат экспорта: Binance → "Transaction History" → CSV.
Колонки: UTC_Time, Account, Operation, Coin, Change, Remark
"""
from __future__ import annotations

from tax_core.importers._base import _dec, _parse_dt, open_csv, pick
from tax_core.models.raw import RawTransaction
from tax_core.models.transaction import TxType
from tax_core.money import ZERO

_DT_FMT = "%Y-%m-%d %H:%M:%S"

# Маппинг Binance Operation → TxType
_OP_MAP: dict[str, TxType] = {
    "buy": TxType.BUY,
    "sell": TxType.SELL,
    "trading": TxType.TRADE,
    "fee": TxType.FEE,
    "commission": TxType.FEE,
    "commission history": TxType.FEE,
    "deposit": TxType.DEPOSIT,
    "fiat deposit": TxType.DEPOSIT,
    "withdraw": TxType.WITHDRAWAL,
    "fiat withdraw": TxType.WITHDRAWAL,
    "withdrawal": TxType.WITHDRAWAL,
    "transfer": TxType.TRANSFER,
    "mining": TxType.MINING,
    "staking rewards": TxType.STAKING,
    "simple earn flexible interest": TxType.STAKING,
    "simple earn locked rewards": TxType.STAKING,
    "launchpool interest": TxType.STAKING,
    "savings interest": TxType.STAKING,
    "savings purchase": TxType.TRANSFER,
    "savings principal redemption": TxType.TRANSFER,
    "airdrop assets": TxType.AIRDROP,
    "airdrop": TxType.AIRDROP,
    "p2p transfer": TxType.P2P,
    "p2p trading": TxType.P2P,
    "the transfer of assets from main account to funding wallet": TxType.TRANSFER,
    "asset conversion transfer": TxType.TRANSFER,
    "small assets exchange bnb": TxType.TRADE,
    "convert": TxType.TRADE,
}


def _classify(operation: str) -> TxType:
    key = operation.lower().strip()
    return _OP_MAP.get(key, TxType.DEPOSIT)


def parse_binance_csv(content: str | bytes, *, source: str = "binance") -> list[RawTransaction]:
    """Разобрать Binance Transaction History CSV."""
    rows = open_csv(content)
    result: list[RawTransaction] = []

    for row in rows:
        raw_time = pick(row, "UTC_Time", "Date(UTC)", "Time")
        raw_op = pick(row, "Operation", "Type")
        raw_coin = pick(row, "Coin", "Asset")
        raw_change = pick(row, "Change", "Amount")

        if not raw_time or not raw_coin:
            continue

        try:
            ts = _parse_dt(raw_time, _DT_FMT)
        except ValueError:
            try:
                ts = _parse_dt(raw_time, "%Y-%m-%d")
            except ValueError:
                continue

        tx_type = _classify(raw_op)
        amount = abs(_dec(raw_change))
        if amount == ZERO:
            continue

        external_id = f"binance:{raw_time}:{raw_op}:{raw_coin}:{raw_change}"

        result.append(
            RawTransaction(
                ts=ts,
                type=tx_type,
                asset=raw_coin.upper(),
                amount=amount,
                external_id=external_id,
                source=source,
            )
        )

    return result
