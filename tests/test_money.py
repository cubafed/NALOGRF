"""Тесты денежной арифметики."""
from __future__ import annotations

from decimal import Decimal

import pytest
from tax_core.money import D, round_rub, round_tax


def test_d_rejects_float() -> None:
    with pytest.raises(TypeError):
        D(1.1)  # type: ignore[arg-type]


def test_d_from_str_and_int() -> None:
    assert D("1.10") == Decimal("1.10")
    assert D(5) == Decimal("5")


def test_round_tax_half_up() -> None:
    assert round_tax(D("100.49")) == Decimal("100")
    assert round_tax(D("100.50")) == Decimal("101")
    assert round_tax(D("100.51")) == Decimal("101")


def test_round_rub_to_kopecks() -> None:
    assert round_rub(D("1.005")) == Decimal("1.01")
    assert round_rub(D("1.004")) == Decimal("1.00")
