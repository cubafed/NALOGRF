"""Тесты CSV-парсеров бирж."""
from __future__ import annotations

from datetime import datetime

from tax_core.importers.binance import parse_binance_csv
from tax_core.importers.bybit import parse_bybit_csv
from tax_core.importers.generic import ColumnMap, parse_generic_csv
from tax_core.importers.okx import parse_okx_csv
from tax_core.models.transaction import TxType
from tax_core.money import D

# --- Binance ---

BINANCE_CSV = """UTC_Time,Account,Operation,Coin,Change,Remark
2025-01-10 12:00:00,Spot,Buy,BTC,0.5,
2025-01-11 15:30:00,Spot,Sell,ETH,-2,
2025-01-12 09:00:00,Spot,Staking Rewards,ETH,0.01,
2025-01-13 10:00:00,Spot,Transfer,BTC,0.1,
2025-01-14 11:00:00,Spot,Fee,-0.001,BNB,
"""


def test_binance_buy():
    txs = parse_binance_csv(BINANCE_CSV)
    buys = [t for t in txs if t.type == TxType.BUY]
    assert len(buys) == 1
    assert buys[0].asset == "BTC"
    assert buys[0].amount == D("0.5")
    assert buys[0].ts == datetime(2025, 1, 10, 12, 0, 0)


def test_binance_sell():
    txs = parse_binance_csv(BINANCE_CSV)
    sells = [t for t in txs if t.type == TxType.SELL]
    assert len(sells) == 1
    assert sells[0].asset == "ETH"
    assert sells[0].amount == D("2")


def test_binance_staking():
    txs = parse_binance_csv(BINANCE_CSV)
    stakings = [t for t in txs if t.type == TxType.STAKING]
    assert len(stakings) == 1
    assert stakings[0].asset == "ETH"


def test_binance_transfer():
    txs = parse_binance_csv(BINANCE_CSV)
    transfers = [t for t in txs if t.type == TxType.TRANSFER]
    assert any(t.asset == "BTC" for t in transfers)


def test_binance_external_id_unique():
    txs = parse_binance_csv(BINANCE_CSV)
    ids = [t.external_id for t in txs if t.external_id]
    assert len(ids) == len(set(ids))


def test_binance_source():
    txs = parse_binance_csv(BINANCE_CSV, source="my_binance")
    assert all(t.source == "my_binance" for t in txs)


# --- Bybit ---

BYBIT_CSV = """Date,Type,Asset,Amount,Fee,Fee Currency,Transaction ID
2025-02-01 10:00:00,Buy,BTC,0.25,10,USDT,bybit001
2025-02-02 11:00:00,Sell,ETH,1.5,5,USDT,bybit002
2025-02-03 08:00:00,Interest,BTC,0.0001,,BTC,bybit003
2025-02-04 09:00:00,Deposit,USDT,5000,,USDT,bybit004
"""


def test_bybit_buy():
    txs = parse_bybit_csv(BYBIT_CSV)
    buys = [t for t in txs if t.type == TxType.BUY]
    assert any(t.asset == "BTC" and t.amount == D("0.25") for t in buys)


def test_bybit_sell():
    txs = parse_bybit_csv(BYBIT_CSV)
    sells = [t for t in txs if t.type == TxType.SELL]
    assert any(t.asset == "ETH" for t in sells)


def test_bybit_fee_parsed():
    txs = parse_bybit_csv(BYBIT_CSV)
    buy = next(t for t in txs if t.type == TxType.BUY and t.asset == "BTC")
    assert buy.fee_amount == D("10")
    assert buy.fee_asset == "USDT"


def test_bybit_external_id():
    txs = parse_bybit_csv(BYBIT_CSV)
    ids = {t.external_id for t in txs}
    assert "bybit001" in ids


# --- OKX ---

OKX_CSV = """Time,Type,Currency,Amount,Fee,Fee Currency,OrderId
2025-03-05 14:00:00,Buy,BTC,0.1,0.001,BTC,okx001
2025-03-06 16:00:00,Sell,ETH,5,,ETH,okx002
2025-03-07 08:00:00,Staking,DOT,100,,DOT,okx003
"""


def test_okx_buy():
    txs = parse_okx_csv(OKX_CSV)
    buys = [t for t in txs if t.type == TxType.BUY]
    assert any(t.asset == "BTC" for t in buys)


def test_okx_sell():
    txs = parse_okx_csv(OKX_CSV)
    sells = [t for t in txs if t.type == TxType.SELL]
    assert any(t.asset == "ETH" and t.amount == D("5") for t in sells)


def test_okx_staking():
    txs = parse_okx_csv(OKX_CSV)
    stakings = [t for t in txs if t.type == TxType.STAKING]
    assert any(t.asset == "DOT" for t in stakings)


def test_okx_external_id():
    txs = parse_okx_csv(OKX_CSV)
    ids = {t.external_id for t in txs}
    assert "okx001" in ids


# --- Generic ---

GENERIC_CSV = """datetime,side,ticker,qty,price_rub,tx_id
2025-04-01 10:00:00,BUY,SOL,10,15000,gx001
2025-04-02 12:00:00,SELL,SOL,5,18000,gx002
"""

GENERIC_MAP = ColumnMap(
    timestamp=["datetime"],
    type=["side"],
    asset=["ticker"],
    amount=["qty"],
    fiat_currency=None,
    fiat_amount=["price_rub"],
    external_id=["tx_id"],
    source="generic_test",
)


def test_generic_buy():
    txs = parse_generic_csv(GENERIC_CSV, GENERIC_MAP)
    buys = [t for t in txs if t.type == TxType.BUY]
    assert any(t.asset == "SOL" and t.amount == D("10") for t in buys)


def test_generic_sell():
    txs = parse_generic_csv(GENERIC_CSV, GENERIC_MAP)
    sells = [t for t in txs if t.type == TxType.SELL]
    assert any(t.asset == "SOL" and t.amount == D("5") for t in sells)


def test_generic_external_id():
    txs = parse_generic_csv(GENERIC_CSV, GENERIC_MAP)
    ids = {t.external_id for t in txs}
    assert "gx001" in ids
    assert "gx002" in ids


def test_generic_source():
    txs = parse_generic_csv(GENERIC_CSV, GENERIC_MAP)
    assert all(t.source == "generic_test" for t in txs)
