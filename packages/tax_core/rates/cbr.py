"""Курсы валют ЦБ РФ.

В скелете реализован StaticRateProvider (для тестов и оффлайна). Боевой
провайдер, тянущий daily-XML с cbr.ru и кэширующий его, появится в Фазе 1/2 —
здесь зафиксирован интерфейс RateProvider.
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Protocol


class RateProvider(Protocol):
    """Источник курса рубля к валюте на дату."""

    def rate_to_rub(self, currency: str, on: date) -> Decimal:
        """Сколько рублей за 1 единицу `currency` на дату `on`."""
        ...


class StaticRateProvider:
    """Курсы из заранее заданной таблицы. Для тестов и детерминированных расчётов."""

    def __init__(self, rates: dict[tuple[str, date], Decimal]) -> None:
        self._rates = dict(rates)

    def rate_to_rub(self, currency: str, on: date) -> Decimal:
        if currency.upper() == "RUB":
            return Decimal("1")
        try:
            return self._rates[(currency.upper(), on)]
        except KeyError as exc:
            raise LookupError(f"нет курса {currency!r} на {on.isoformat()}") from exc
