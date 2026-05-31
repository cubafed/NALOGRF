"""Котировки криптовалют в рублях."""
from __future__ import annotations

import json
from collections.abc import Callable
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Protocol
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import urlopen

from tax_core.money import D, round_rub

STABLECOINS = frozenset({"USDT", "USDC", "BUSD", "DAI", "TUSD", "USDP", "FDUSD", "USD"})


class CryptoQuoteProvider(Protocol):
    """Источник рыночной цены крипто-актива в рублях."""

    def price_rub(self, asset: str, on: date) -> Decimal:
        """Сколько рублей за 1 единицу `asset` на дату `on`."""
        ...


class StaticCryptoQuoteProvider:
    """Фиксированные котировки для тестов."""

    def __init__(self, prices: dict[tuple[str, date], Decimal]) -> None:
        self._prices = dict(prices)

    def price_rub(self, asset: str, on: date) -> Decimal:
        try:
            return self._prices[(asset.upper(), on)]
        except KeyError as exc:
            raise LookupError(f"нет котировки {asset!r} на {on.isoformat()}") from exc


def _binance_symbol(asset: str, quote: str = "USDT") -> str:
    return f"{asset.upper()}{quote.upper()}"


def fetch_binance_daily_close(asset: str, on: date, *, timeout: float = 30.0) -> Decimal:
    """Цена закрытия дня с Binance (USDT-пара) в USDT."""
    day_start = datetime(on.year, on.month, on.day, tzinfo=UTC)
    start_ms = int(day_start.timestamp() * 1000)
    params = urlencode(
        {
            "symbol": _binance_symbol(asset),
            "interval": "1d",
            "startTime": start_ms,
            "limit": 1,
        }
    )
    url = f"https://api.binance.com/api/v3/klines?{params}"
    try:
        with urlopen(url, timeout=timeout) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except URLError as exc:
        raise LookupError(f"не удалось загрузить котировку Binance для {asset}") from exc

    if not payload:
        raise LookupError(f"нет свечи Binance для {asset} на {on.isoformat()}")
    close_price = payload[0][4]
    return D(str(close_price))


class BinanceQuoteProvider:
    """Котировки через Binance klines × курс USD ЦБ."""

    def __init__(
        self,
        cbr: CryptoQuoteProvider | object,
        *,
        usd_rate: Callable[[date], Decimal] | None = None,
        fetcher: Callable[[str, date], Decimal] | None = None,
    ) -> None:
        self._cbr = cbr
        self._usd_rate = usd_rate
        self._fetcher = fetcher or fetch_binance_daily_close

    def price_rub(self, asset: str, on: date) -> Decimal:
        asset = asset.upper()
        if asset in STABLECOINS:
            return self._stable_to_rub(on)
        usdt_price = self._fetcher(asset, on)
        usd_rub = self._resolve_usd_rub(on)
        return round_rub(usdt_price * usd_rub)

    def _resolve_usd_rub(self, on: date) -> Decimal:
        if self._usd_rate is not None:
            return self._usd_rate(on)
        return self._cbr.rate_to_rub("USD", on)  # type: ignore[attr-defined]

    def _stable_to_rub(self, on: date) -> Decimal:
        if self._usd_rate is not None:
            return self._usd_rate(on)
        return self._cbr.rate_to_rub("USD", on)  # type: ignore[attr-defined]


def crypto_to_rub(
    amount: Decimal,
    asset: str,
    on: date,
    quotes: CryptoQuoteProvider,
    *,
    rate_source: str = "MARKET",
) -> tuple[Decimal, str]:
    """Оценить количество крипты в рублях по рыночной котировке."""
    price = quotes.price_rub(asset.upper(), on)
    return round_rub(amount * price), rate_source
