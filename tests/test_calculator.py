"""Сквозные golden-тесты расчёта за год."""
from __future__ import annotations

from datetime import datetime

from tax_core.engine.calculator import calculate_year
from tax_core.models.transaction import NormalizedTx, TxType
from tax_core.money import D


def tx(
    day: int, type_: TxType, asset: str, amount: str, rub: str, fee: str = "0"
) -> NormalizedTx:
    return NormalizedTx(
        ts=datetime(2025, 1, day),
        type=type_,
        asset=asset,
        amount=D(amount),
        rub_value=D(rub),
        fee_rub=D(fee),
    )


def test_simple_gain_below_threshold() -> None:
    txs = [
        tx(1, TxType.BUY, "BTC", "1", "1000000"),
        tx(5, TxType.SELL, "BTC", "1", "2500000"),
    ]
    res = calculate_year(2025, txs)
    assert res.financial_result_rub == D("1500000")
    assert res.tax_base_rub == D("1500000")
    assert res.tax_rub == D("195000")  # 13%


def test_gain_crossing_threshold() -> None:
    txs = [
        tx(1, TxType.BUY, "BTC", "1", "1000000"),
        tx(5, TxType.SELL, "BTC", "1", "4000000"),
    ]
    res = calculate_year(2025, txs)
    assert res.financial_result_rub == D("3000000")
    # 2.4M*13% + 0.6M*15% = 312000 + 90000
    assert res.tax_rub == D("402000")


def test_loss_gives_zero_tax() -> None:
    txs = [
        tx(1, TxType.BUY, "BTC", "1", "3000000"),
        tx(5, TxType.SELL, "BTC", "1", "2000000"),
    ]
    res = calculate_year(2025, txs)
    assert res.financial_result_rub == D("-1000000")
    assert res.tax_base_rub == D("0")
    assert res.tax_rub == D("0")


def test_transfer_between_own_wallets_is_not_income() -> None:
    txs = [
        tx(1, TxType.BUY, "BTC", "1", "1000000"),
        tx(2, TxType.TRANSFER, "BTC", "1", "1500000"),  # перевод между своими
        tx(5, TxType.SELL, "BTC", "1", "2000000"),
    ]
    res = calculate_year(2025, txs)
    assert res.financial_result_rub == D("1000000")
    assert res.tax_rub == D("130000")


def test_fee_reduces_result() -> None:
    txs = [
        tx(1, TxType.BUY, "BTC", "1", "1000000"),
        tx(5, TxType.SELL, "BTC", "1", "2000000", fee="50000"),
    ]
    res = calculate_year(2025, txs)
    assert res.fees_rub == D("50000")
    assert res.financial_result_rub == D("950000")
    assert res.tax_rub == D("123500")  # 950000 * 13%


def test_used_threshold_pushes_into_high_band() -> None:
    # порог 13% полностью занят прочими доходами → вся база по 15%
    txs = [
        tx(1, TxType.BUY, "BTC", "1", "1000000"),
        tx(5, TxType.SELL, "BTC", "1", "2000000"),
    ]
    res = calculate_year(2025, txs, used_threshold_rub=D("2400000"))
    assert res.tax_base_rub == D("1000000")
    assert res.tax_rub == D("150000")  # 15%
