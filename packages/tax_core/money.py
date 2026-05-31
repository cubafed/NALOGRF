"""Денежная арифметика на Decimal.

float в денежной логике ЗАПРЕЩЁН: двоичный float не представляет десятичные
дроби точно и накапливает ошибку. Все суммы — Decimal, создаются из str/int
через D().
"""
from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal, getcontext

# Запас точности для промежуточных вычислений (крипта — до 18+ знаков).
getcontext().prec = 50

#: Шаг округления рублёвых сумм (копейки).
RUB_QUANT = Decimal("0.01")
#: Шаг округления количества крипто-актива по умолчанию (8 знаков).
ASSET_QUANT = Decimal("0.00000001")

ZERO = Decimal("0")


def D(value: str | int | Decimal) -> Decimal:
    """Безопасно создать Decimal.

    float отвергаем намеренно — чтобы потеря точности не попала в расчёт.
    """
    if isinstance(value, float):
        raise TypeError(
            "float запрещён в денежной логике: передавай str или Decimal, "
            f"получено {value!r}"
        )
    return Decimal(value)


def round_tax(amount: Decimal) -> Decimal:
    """Округлить сумму налога до полного рубля по правилам НК РФ.

    Менее 50 коп. — отбрасывается, 50 коп. и более — округляется до рубля.
    """
    return amount.quantize(Decimal("1"), rounding=ROUND_HALF_UP)


def round_rub(amount: Decimal) -> Decimal:
    """Округлить рублёвую сумму до копеек (half-up)."""
    return amount.quantize(RUB_QUANT, rounding=ROUND_HALF_UP)
