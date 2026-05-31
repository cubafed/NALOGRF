"""Golden-тесты FIFO-учёта лотов."""
from __future__ import annotations

from datetime import datetime

from tax_core.engine.fifo import FifoLedger
from tax_core.money import D


def dt(day: int) -> datetime:
    return datetime(2025, 1, day)


def test_consumes_earliest_lot_first() -> None:
    led = FifoLedger()
    led.acquire("BTC", D("1"), D("1000000"), dt(1))
    led.acquire("BTC", D("1"), D("2000000"), dt(2))

    res = led.dispose("BTC", D("1"), D("2500000"), dt(3))

    assert res.cost_rub == D("1000000")  # списан самый ранний лот
    assert res.gain_rub == D("1500000")
    rem = led.remaining_lots()
    assert len(rem) == 1
    assert rem[0].amount == D("1")
    assert rem[0].cost_rub == D("2000000")


def test_partial_lot() -> None:
    led = FifoLedger()
    led.acquire("ETH", D("10"), D("1000000"), dt(1))  # unit = 100000

    res = led.dispose("ETH", D("3"), D("450000"), dt(2))

    assert res.cost_rub == D("300000")
    assert res.gain_rub == D("150000")
    rem = led.remaining_lots()
    assert rem[0].amount == D("7")
    assert rem[0].cost_rub == D("700000")


def test_disposal_spans_two_lots() -> None:
    led = FifoLedger()
    led.acquire("BTC", D("1"), D("1000000"), dt(1))
    led.acquire("BTC", D("1"), D("2000000"), dt(2))

    res = led.dispose("BTC", D("1.5"), D("3000000"), dt(3))

    # 1 целый лот (1 млн) + 0.5 второго (1 млн) = 2 млн стоимости
    assert res.cost_rub == D("2000000")
    assert res.gain_rub == D("1000000")
    assert len(res.consumed) == 2


def test_shortfall_warns_and_zero_cost() -> None:
    led = FifoLedger()
    led.acquire("DOGE", D("100"), D("10000"), dt(1))

    res = led.dispose("DOGE", D("150"), D("30000"), dt(2))

    assert res.cost_rub == D("10000")  # учтена лишь подтверждённая часть
    assert res.warnings
    assert not led.remaining_lots()
