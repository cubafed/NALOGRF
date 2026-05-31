"""Тесты нормализатора RawTransaction → NormalizedTx."""
from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

import pytest
from tax_core.models.raw import RawTransaction
from tax_core.models.transaction import TxType
from tax_core.money import D
from tax_core.normalizer import Normalizer
from tax_core.rates.cbr import StaticRateProvider
from tax_core.rates.crypto import StaticCryptoQuoteProvider


def _cbr(rates: dict[tuple[str, date], Decimal]) -> StaticRateProvider:
    return StaticRateProvider(rates)


def _quotes(prices: dict[tuple[str, date], Decimal]) -> StaticCryptoQuoteProvider:
    return StaticCryptoQuoteProvider(prices)


ON = date(2025, 3, 15)
TS = datetime(2025, 3, 15, 12, 0, 0)


def _norm(**kwargs) -> Normalizer:
    cbr = kwargs.get("cbr", _cbr({("USD", ON): D("90"), ("EUR", ON): D("100")}))
    quotes = kwargs.get("quotes", _quotes({("BTC", ON): D("9000000"), ("ETH", ON): D("300000")}))
    return Normalizer(cbr=cbr, quotes=quotes)


# --- BUY/SELL за фиат ---

def test_buy_with_fiat():
    n = _norm()
    raw = RawTransaction(
        ts=TS, type=TxType.BUY, asset="BTC", amount=D("0.5"),
        fiat_currency="USD", fiat_amount=D("25000"), external_id="t1",
    )
    txs = n.normalize([raw])
    assert len(txs) == 1
    assert txs[0].type == TxType.BUY
    assert txs[0].asset == "BTC"
    assert txs[0].rub_value == D("2250000")  # 25000 * 90
    assert txs[0].rate_source == "CBR"


def test_sell_with_fiat():
    n = _norm()
    raw = RawTransaction(
        ts=TS, type=TxType.SELL, asset="ETH", amount=D("2"),
        fiat_currency="EUR", fiat_amount=D("1000"), external_id="t2",
    )
    txs = n.normalize([raw])
    assert txs[0].type == TxType.SELL
    assert txs[0].rub_value == D("100000")  # 1000 * 100


def test_buy_rub_direct():
    n = _norm()
    raw = RawTransaction(
        ts=TS, type=TxType.BUY, asset="BTC", amount=D("1"),
        fiat_currency="RUB", fiat_amount=D("8500000"), external_id="t3",
    )
    txs = n.normalize([raw])
    assert txs[0].rub_value == D("8500000")
    assert txs[0].rate_source == "DIRECT"


# --- TRADE (крипта↔крипта) ---

def test_trade_splits_into_sell_buy():
    n = _norm()
    raw = RawTransaction(
        ts=TS, type=TxType.TRADE,
        asset="BTC", amount=D("0.1"),
        counter_asset="ETH", counter_amount=D("3"),
        external_id="trade1",
    )
    txs = n.normalize([raw])
    assert len(txs) == 2
    types = {t.type for t in txs}
    assert types == {TxType.SELL, TxType.BUY}
    sell = next(t for t in txs if t.type == TxType.SELL)
    buy = next(t for t in txs if t.type == TxType.BUY)
    assert sell.asset == "BTC"
    assert buy.asset == "ETH"
    # rub_value = среднее двух оценок (0.1*9000000 + 3*300000) / 2 = (900000+900000)/2 = 900000
    assert sell.rub_value == D("900000")
    assert buy.rub_value == D("900000")


def test_trade_missing_counter_raises():
    n = _norm()
    raw = RawTransaction(
        ts=TS, type=TxType.TRADE, asset="BTC", amount=D("1"),
    )
    with pytest.raises(ValueError, match="counter_asset"):
        n.normalize([raw])


# --- Майнинг/стейкинг/airdrop ---

def test_staking_rub_from_market():
    n = _norm()
    raw = RawTransaction(
        ts=TS, type=TxType.STAKING, asset="ETH", amount=D("1"), external_id="s1",
    )
    txs = n.normalize([raw])
    assert txs[0].type == TxType.STAKING
    assert txs[0].rub_value == D("300000")
    assert txs[0].rate_source == "MARKET"


def test_mining_rub_from_market():
    n = _norm()
    raw = RawTransaction(
        ts=TS, type=TxType.MINING, asset="BTC", amount=D("0.01"), external_id="m1",
    )
    txs = n.normalize([raw])
    assert txs[0].rub_value == D("90000")  # 0.01 * 9000000


# --- TRANSFER — не формирует доход ---

def test_transfer_rub_value_zero():
    n = _norm()
    raw = RawTransaction(
        ts=TS, type=TxType.TRANSFER, asset="BTC", amount=D("1"), external_id="tr1",
    )
    txs = n.normalize([raw])
    assert txs[0].type == TxType.TRANSFER
    assert txs[0].rub_value == D("0")


# --- Комиссии ---

def test_fee_in_fiat():
    cbr = _cbr({("USD", ON): D("90"), ("EUR", ON): D("100")})
    quotes = _quotes({("BTC", ON): D("9000000"), ("ETH", ON): D("300000")})
    n = Normalizer(cbr=cbr, quotes=quotes)
    raw = RawTransaction(
        ts=TS, type=TxType.BUY, asset="BTC", amount=D("1"),
        fiat_currency="USD", fiat_amount=D("100000"),
        fee_asset="USD", fee_amount=D("10"),
        external_id="fee1",
    )
    txs = n.normalize([raw])
    assert txs[0].fee_rub == D("900")  # 10 * 90


def test_fee_in_crypto():
    cbr = _cbr({("USD", ON): D("90"), ("EUR", ON): D("100")})
    quotes = _quotes({("BTC", ON): D("9000000"), ("ETH", ON): D("300000")})
    n = Normalizer(cbr=cbr, quotes=quotes)
    raw = RawTransaction(
        ts=TS, type=TxType.BUY, asset="ETH", amount=D("1"),
        fiat_currency="USD", fiat_amount=D("3000"),
        fee_asset="BTC", fee_amount=D("0.0001"),
        external_id="fee2",
    )
    txs = n.normalize([raw])
    assert txs[0].fee_rub == D("900")  # 0.0001 * 9000000


# --- Дедупликация ---

def test_deduplication_by_external_id():
    n = _norm()
    raw = RawTransaction(
        ts=TS, type=TxType.BUY, asset="BTC", amount=D("1"),
        fiat_currency="RUB", fiat_amount=D("1000000"),
        external_id="dup1",
    )
    txs = n.normalize([raw, raw])
    assert len(txs) == 1


def test_no_dedup_without_external_id():
    n = _norm()
    raw = RawTransaction(
        ts=TS, type=TxType.BUY, asset="BTC", amount=D("1"),
        fiat_currency="RUB", fiat_amount=D("1000000"),
        external_id="",
    )
    txs = n.normalize([raw, raw])
    assert len(txs) == 2


# --- override ---

def test_rub_value_override():
    n = _norm()
    raw = RawTransaction(
        ts=TS, type=TxType.BUY, asset="BTC", amount=D("1"),
        rub_value_override=D("7777777"),
        rate_source_override="MANUAL",
        external_id="ov1",
    )
    txs = n.normalize([raw])
    assert txs[0].rub_value == D("7777777")
    assert txs[0].rate_source == "MANUAL"
