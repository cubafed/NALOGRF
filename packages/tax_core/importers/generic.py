"""Универсальный CSV-парсер с маппингом колонок.

Позволяет подключить любую биржу через конфигурацию полей.
"""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

from tax_core.importers._base import _dec, open_csv, pick
from tax_core.models.raw import RawTransaction
from tax_core.models.transaction import TxType
from tax_core.money import ZERO


@dataclass
class ColumnMap:
    """Маппинг колонок CSV к полям RawTransaction."""

    timestamp: list[str]
    type: list[str]
    asset: list[str]
    amount: list[str]
    counter_asset: list[str] | None = None
    counter_amount: list[str] | None = None
    fiat_currency: list[str] | None = None
    fiat_amount: list[str] | None = None
    fee_asset: list[str] | None = None
    fee_amount: list[str] | None = None
    external_id: list[str] | None = None
    dt_format: str = "%Y-%m-%d %H:%M:%S"
    type_mapper: Callable[[str], TxType] | None = None
    source: str = "generic"


def _default_type_mapper(value: str) -> TxType:
    val = value.lower().strip()
    mapping = {
        "buy": TxType.BUY,
        "sell": TxType.SELL,
        "trade": TxType.TRADE,
        "deposit": TxType.DEPOSIT,
        "withdrawal": TxType.WITHDRAWAL,
        "withdraw": TxType.WITHDRAWAL,
        "transfer": TxType.TRANSFER,
        "mining": TxType.MINING,
        "staking": TxType.STAKING,
        "airdrop": TxType.AIRDROP,
        "p2p": TxType.P2P,
        "fee": TxType.FEE,
    }
    for key, tx_type in mapping.items():
        if key in val:
            return tx_type
    return TxType.DEPOSIT


def parse_generic_csv(
    content: str | bytes,
    col_map: ColumnMap,
) -> list[RawTransaction]:
    """Разобрать CSV с произвольными колонками по конфигурации ColumnMap."""
    rows = open_csv(content)
    type_mapper = col_map.type_mapper or _default_type_mapper
    result: list[RawTransaction] = []

    for i, row in enumerate(rows):
        raw_time = pick(row, *col_map.timestamp)
        raw_type = pick(row, *col_map.type)
        raw_asset = pick(row, *col_map.asset)
        raw_amount = pick(row, *col_map.amount)

        if not raw_time or not raw_asset:
            continue

        try:
            ts = datetime.strptime(raw_time.strip(), col_map.dt_format)
        except ValueError:
            continue

        tx_type = type_mapper(raw_type)
        amount = abs(_dec(raw_amount))
        if amount == ZERO:
            continue

        counter_asset = (
            pick(row, *col_map.counter_asset) if col_map.counter_asset else None
        ) or None
        counter_amount_raw = (
            pick(row, *col_map.counter_amount) if col_map.counter_amount else ""
        )
        counter_amount = abs(_dec(counter_amount_raw)) if counter_amount_raw else None

        fiat_currency = (
            pick(row, *col_map.fiat_currency) if col_map.fiat_currency else None
        ) or None
        fiat_amount_raw = (
            pick(row, *col_map.fiat_amount) if col_map.fiat_amount else ""
        )
        fiat_amount = abs(_dec(fiat_amount_raw)) if fiat_amount_raw else None

        fee_asset = (
            pick(row, *col_map.fee_asset) if col_map.fee_asset else None
        ) or None
        fee_amount_raw = (
            pick(row, *col_map.fee_amount) if col_map.fee_amount else ""
        )
        fee_amount = abs(_dec(fee_amount_raw)) if fee_amount_raw else None

        ext_id_raw = (
            pick(row, *col_map.external_id) if col_map.external_id else ""
        )
        external_id = ext_id_raw or f"{col_map.source}:{i}:{raw_time}:{raw_asset}"

        result.append(
            RawTransaction(
                ts=ts,
                type=tx_type,
                asset=raw_asset.upper(),
                amount=amount,
                counter_asset=counter_asset.upper() if counter_asset else None,
                counter_amount=counter_amount,
                fiat_currency=fiat_currency.upper() if fiat_currency else None,
                fiat_amount=fiat_amount,
                fee_asset=fee_asset.upper() if fee_asset else None,
                fee_amount=fee_amount,
                external_id=external_id,
                source=col_map.source,
            )
        )

    return result
