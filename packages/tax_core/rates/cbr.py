"""Курсы валют ЦБ РФ."""
from __future__ import annotations

import xml.etree.ElementTree as ET
from collections.abc import Callable
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Protocol
from urllib.error import URLError
from urllib.request import urlopen

from tax_core.money import D, round_rub

CBR_DAILY_URL = "https://www.cbr.ru/scripts/XML_daily.asp?date_req={day:02d}/{month:02d}/{year}"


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
            return D("1")
        try:
            return self._rates[(currency.upper(), on)]
        except KeyError as exc:
            raise LookupError(f"нет курса {currency!r} на {on.isoformat()}") from exc


def parse_cbr_daily_xml(content: str) -> dict[str, Decimal]:
    """Разобрать daily-XML ЦБ РФ в словарь {CharCode: рублей за 1 единицу}."""
    root = ET.fromstring(content)
    rates: dict[str, Decimal] = {"RUB": D("1")}
    for valute in root.findall("Valute"):
        code = valute.findtext("CharCode")
        if not code:
            continue
        nominal = D(valute.findtext("Nominal", "1"))
        raw_value = valute.findtext("Value", "0").replace(",", ".")
        value = D(raw_value)
        rates[code.upper()] = value / nominal
    return rates


def fetch_cbr_rates(on: date, *, timeout: float = 30.0) -> dict[str, Decimal]:
    """Загрузить курсы ЦБ РФ на дату с cbr.ru."""
    url = CBR_DAILY_URL.format(day=on.day, month=on.month, year=on.year)
    try:
        with urlopen(url, timeout=timeout) as response:
            content = response.read().decode("utf-8")
    except URLError as exc:
        raise LookupError(f"не удалось загрузить курсы ЦБ на {on.isoformat()}") from exc
    rates = parse_cbr_daily_xml(content)
    if len(rates) <= 1:
        raise LookupError(f"пустой ответ ЦБ на {on.isoformat()}")
    return rates


class CbrRateProvider:
    """Боевой провайдер курсов ЦБ РФ с кэшем и откатом на предыдущие дни."""

    def __init__(
        self,
        *,
        cache_dir: Path | None = None,
        max_lookback_days: int = 10,
        fetcher: Callable[[date], dict[str, Decimal]] | None = None,
    ) -> None:
        self._cache_dir = cache_dir
        self._max_lookback_days = max_lookback_days
        self._fetcher = fetcher or fetch_cbr_rates
        self._memory: dict[date, dict[str, Decimal]] = {}

    def rate_to_rub(self, currency: str, on: date) -> Decimal:
        cur = currency.upper()
        if cur == "RUB":
            return D("1")
        rates = self._rates_for_date(on)
        try:
            return rates[cur]
        except KeyError as exc:
            raise LookupError(f"нет курса {currency!r} на {on.isoformat()}") from exc

    def _rates_for_date(self, on: date) -> dict[str, Decimal]:
        if on in self._memory:
            return self._memory[on]

        cached = self._load_from_disk(on)
        if cached is not None:
            self._memory[on] = cached
            return cached

        for offset in range(self._max_lookback_days + 1):
            candidate = on - timedelta(days=offset)
            if candidate in self._memory:
                rates = self._memory[candidate]
                self._memory[on] = rates
                return rates

            disk_rates = self._load_from_disk(candidate)
            if disk_rates is not None:
                self._memory[candidate] = disk_rates
                self._memory[on] = disk_rates
                return disk_rates

            try:
                fetched = self._fetcher(candidate)
            except LookupError:
                continue

            self._memory[candidate] = fetched
            self._save_to_disk(candidate, fetched)
            self._memory[on] = fetched
            return fetched

        raise LookupError(
            f"не удалось получить курсы ЦБ за {self._max_lookback_days} дней до {on.isoformat()}"
        )

    def _cache_path(self, on: date) -> Path | None:
        if self._cache_dir is None:
            return None
        return self._cache_dir / f"{on.isoformat()}.xml.json"

    def _load_from_disk(self, on: date) -> dict[str, Decimal] | None:
        path = self._cache_path(on)
        if path is None or not path.exists():
            return None
        import json

        data = json.loads(path.read_text(encoding="utf-8"))
        return {code: D(value) for code, value in data.items()}

    def _save_to_disk(self, on: date, rates: dict[str, Decimal]) -> None:
        path = self._cache_path(on)
        if path is None:
            return
        import json

        path.parent.mkdir(parents=True, exist_ok=True)
        payload = {code: str(rate) for code, rate in rates.items()}
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def fiat_to_rub(
    amount: Decimal,
    currency: str,
    on: date,
    provider: RateProvider,
    *,
    rate_source: str = "CBR",
) -> tuple[Decimal, str]:
    """Перевести сумму в фиате/стейбле в рубли по курсу провайдера."""
    cur = currency.upper()
    if cur == "RUB":
        return round_rub(amount), "DIRECT"
    rate = provider.rate_to_rub(cur, on)
    return round_rub(amount * rate), rate_source
