"""Тесты провайдера курсов ЦБ РФ."""
from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest
from tax_core.money import D
from tax_core.rates.cbr import (
    CbrRateProvider,
    StaticRateProvider,
    parse_cbr_daily_xml,
)

SAMPLE_XML = """<?xml version="1.0" encoding="windows-1251"?>
<ValCurs Date="01.01.2025" name="Foreign Currency Market">
  <Valute ID="R01235">
    <NumCode>840</NumCode>
    <CharCode>USD</CharCode>
    <Nominal>1</Nominal>
    <Name>Доллар США</Name>
    <Value>90,1234</Value>
  </Valute>
  <Valute ID="R01239">
    <NumCode>978</NumCode>
    <CharCode>EUR</CharCode>
    <Nominal>1</Nominal>
    <Name>Евро</Name>
    <Value>99,5678</Value>
  </Valute>
  <Valute ID="R01010">
    <NumCode>944</NumCode>
    <CharCode>AZN</CharCode>
    <Nominal>10</Nominal>
    <Name>Азербайджанский манат</Name>
    <Value>53,0000</Value>
  </Valute>
</ValCurs>"""


def test_parse_cbr_xml_usd():
    rates = parse_cbr_daily_xml(SAMPLE_XML)
    assert "USD" in rates
    assert rates["USD"] == D("90.1234")


def test_parse_cbr_xml_eur():
    rates = parse_cbr_daily_xml(SAMPLE_XML)
    assert rates["EUR"] == D("99.5678")


def test_parse_cbr_xml_nominal_divides():
    rates = parse_cbr_daily_xml(SAMPLE_XML)
    assert rates["AZN"] == D("5.3000")


def test_parse_cbr_xml_rub_always_one():
    rates = parse_cbr_daily_xml(SAMPLE_XML)
    assert rates["RUB"] == D("1")


def test_static_provider_rub():
    p = StaticRateProvider({})
    assert p.rate_to_rub("RUB", date(2025, 1, 1)) == D("1")


def test_static_provider_found():
    p = StaticRateProvider({("USD", date(2025, 1, 1)): D("90")})
    assert p.rate_to_rub("USD", date(2025, 1, 1)) == D("90")
    assert p.rate_to_rub("usd", date(2025, 1, 1)) == D("90")


def test_static_provider_not_found():
    p = StaticRateProvider({})
    with pytest.raises(LookupError):
        p.rate_to_rub("EUR", date(2025, 1, 1))


def test_cbr_provider_uses_fetcher():
    d = date(2025, 1, 3)
    called_with: list[date] = []

    def fake_fetcher(on: date) -> dict[str, Decimal]:
        called_with.append(on)
        return parse_cbr_daily_xml(SAMPLE_XML)

    provider = CbrRateProvider(fetcher=fake_fetcher)
    rate = provider.rate_to_rub("USD", d)
    assert rate == D("90.1234")
    assert d in called_with


def test_cbr_provider_caches_in_memory():
    calls = 0

    def fake_fetcher(on: date) -> dict[str, Decimal]:
        nonlocal calls
        calls += 1
        return parse_cbr_daily_xml(SAMPLE_XML)

    provider = CbrRateProvider(fetcher=fake_fetcher)
    d = date(2025, 1, 3)
    provider.rate_to_rub("USD", d)
    provider.rate_to_rub("EUR", d)
    assert calls == 1


def test_cbr_provider_lookback_on_missing():
    d_weekend = date(2025, 1, 5)  # воскресенье

    def fake_fetcher(on: date) -> dict[str, Decimal]:
        if on == d_weekend:
            raise LookupError("выходной")
        return parse_cbr_daily_xml(SAMPLE_XML)

    provider = CbrRateProvider(fetcher=fake_fetcher, max_lookback_days=5)
    rate = provider.rate_to_rub("USD", d_weekend)
    assert rate == D("90.1234")


def test_cbr_provider_rub_no_fetch():
    calls = 0

    def fake_fetcher(on: date) -> dict[str, Decimal]:
        nonlocal calls
        calls += 1
        return {}

    provider = CbrRateProvider(fetcher=fake_fetcher)
    assert provider.rate_to_rub("RUB", date(2025, 1, 1)) == D("1")
    assert calls == 0
