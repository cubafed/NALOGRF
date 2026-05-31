"""Нормализатор: RawTransaction → NormalizedTx (с оценкой в рублях).

Конвейер:
1. Если тип TRADE (крипта↔крипта) — разбиваем на пару SELL+BUY.
2. Оцениваем в рублях каждую ногу:
   - RUB → как есть;
   - fiat (USD, EUR…) → курс ЦБ на дату;
   - стейбл (USDT, USDC…) → 1:1 к USD × курс ЦБ;
   - крипта → рыночная котировка в ₽.
3. Комиссии в крипте переводятся так же.
4. Дедупликация по external_id — повторы отбрасываются.
"""
from __future__ import annotations

from collections.abc import Iterable

from tax_core.models.raw import RawTransaction
from tax_core.models.transaction import ACQUISITION_TYPES, NormalizedTx, TxType
from tax_core.money import ZERO, D, round_rub
from tax_core.rates.cbr import RateProvider
from tax_core.rates.crypto import STABLECOINS, CryptoQuoteProvider

FIAT_CODES = frozenset(
    {
        "RUB", "USD", "EUR", "GBP", "CHF", "JPY", "CNY", "TRY", "AED",
        "KZT", "BYN", "UAH", "UZS", "GEL",
    }
)


class Normalizer:
    """Преобразует сырые операции в нормализованные."""

    def __init__(
        self,
        cbr: RateProvider,
        quotes: CryptoQuoteProvider,
    ) -> None:
        self._cbr = cbr
        self._quotes = quotes
        self._seen_ids: set[str] = set()

    def normalize(self, raw: Iterable[RawTransaction]) -> list[NormalizedTx]:
        result: list[NormalizedTx] = []
        for tx in raw:
            if tx.external_id and tx.external_id in self._seen_ids:
                continue
            if tx.external_id:
                self._seen_ids.add(tx.external_id)
            result.extend(self._convert(tx))
        return result

    def _to_rub(self, asset: str, amount: D, on: date) -> tuple[Decimal, str]:  # noqa: F821
        asset = asset.upper()
        if asset == "RUB":
            return round_rub(amount), "DIRECT"
        if asset in FIAT_CODES:
            rate = self._cbr.rate_to_rub(asset, on)
            return round_rub(amount * rate), "CBR"
        if asset in STABLECOINS:
            rate = self._cbr.rate_to_rub("USD", on)
            return round_rub(amount * rate), "CBR_STABLE"
        price = self._quotes.price_rub(asset, on)
        return round_rub(amount * price), "MARKET"

    def _fee_rub(self, tx: RawTransaction) -> Decimal:  # noqa: F821
        if tx.fee_amount is None or tx.fee_asset is None:
            return ZERO
        on = tx.ts.date()
        rub, _ = self._to_rub(tx.fee_asset, tx.fee_amount, on)
        return rub

    def _convert(self, tx: RawTransaction) -> list[NormalizedTx]:
        on = tx.ts.date()
        fee_rub = self._fee_rub(tx)

        # Если заранее указана рублёвая оценка — используем её
        if tx.rub_value_override is not None:
            rub_value = tx.rub_value_override
            rate_source = tx.rate_source_override or "OVERRIDE"
            return [
                NormalizedTx(
                    ts=tx.ts,
                    type=tx.type,
                    asset=tx.asset.upper(),
                    amount=tx.amount,
                    rub_value=rub_value,
                    fee_rub=fee_rub,
                    rate_source=rate_source,
                    external_id=tx.external_id,
                )
            ]

        if tx.type == TxType.TRADE:
            return self._convert_trade(tx, on, fee_rub)

        # Покупка за фиат — rub_value = fiat_amount * rate
        if tx.type == TxType.BUY and tx.fiat_amount and tx.fiat_currency:
            rub_value, rate_source = self._to_rub(tx.fiat_currency, tx.fiat_amount, on)
            return [
                NormalizedTx(
                    ts=tx.ts,
                    type=TxType.BUY,
                    asset=tx.asset.upper(),
                    amount=tx.amount,
                    rub_value=rub_value,
                    fee_rub=fee_rub,
                    rate_source=rate_source,
                    external_id=tx.external_id,
                )
            ]

        # Продажа/P2P за фиат
        if tx.type in (TxType.SELL, TxType.P2P) and tx.fiat_amount and tx.fiat_currency:
            rub_value, rate_source = self._to_rub(tx.fiat_currency, tx.fiat_amount, on)
            return [
                NormalizedTx(
                    ts=tx.ts,
                    type=tx.type,
                    asset=tx.asset.upper(),
                    amount=tx.amount,
                    rub_value=rub_value,
                    fee_rub=fee_rub,
                    rate_source=rate_source,
                    external_id=tx.external_id,
                )
            ]

        # Майнинг/стейкинг/airdrop и прочие приобретения — оцениваем актив
        if tx.type in ACQUISITION_TYPES:
            rub_value, rate_source = self._to_rub(tx.asset, tx.amount, on)
            return [
                NormalizedTx(
                    ts=tx.ts,
                    type=tx.type,
                    asset=tx.asset.upper(),
                    amount=tx.amount,
                    rub_value=rub_value,
                    fee_rub=fee_rub,
                    rate_source=rate_source,
                    external_id=tx.external_id,
                )
            ]

        # TRANSFER, DEPOSIT, WITHDRAWAL — не формируют налогового события
        if tx.type in (TxType.TRANSFER, TxType.DEPOSIT, TxType.WITHDRAWAL, TxType.FEE):
            return [
                NormalizedTx(
                    ts=tx.ts,
                    type=tx.type,
                    asset=tx.asset.upper(),
                    amount=tx.amount,
                    rub_value=ZERO,
                    fee_rub=fee_rub,
                    rate_source="N/A",
                    external_id=tx.external_id,
                )
            ]

        # Fallback — оцениваем актив по рынку
        rub_value, rate_source = self._to_rub(tx.asset, tx.amount, on)
        return [
            NormalizedTx(
                ts=tx.ts,
                type=tx.type,
                asset=tx.asset.upper(),
                amount=tx.amount,
                rub_value=rub_value,
                fee_rub=fee_rub,
                rate_source=rate_source,
                external_id=tx.external_id,
            )
        ]

    def _convert_trade(
        self,
        tx: RawTransaction,
        on: date,  # noqa: F821
        fee_rub: Decimal,  # noqa: F821
    ) -> list[NormalizedTx]:
        """TRADE крипта↔крипта → SELL проданного + BUY купленного."""
        if tx.counter_asset is None or tx.counter_amount is None:
            raise ValueError(
                f"TRADE без counter_asset/counter_amount: {tx.external_id or tx.ts}"
            )
        sell_rub, sell_source = self._to_rub(tx.asset, tx.amount, on)
        buy_rub, buy_source = self._to_rub(tx.counter_asset, tx.counter_amount, on)
        rub_value = round_rub((sell_rub + buy_rub) / D("2"))

        sell = NormalizedTx(
            ts=tx.ts,
            type=TxType.SELL,
            asset=tx.asset.upper(),
            amount=tx.amount,
            rub_value=rub_value,
            fee_rub=fee_rub,
            rate_source=sell_source,
            external_id=tx.external_id + ":sell" if tx.external_id else "",
        )
        buy = NormalizedTx(
            ts=tx.ts,
            type=TxType.BUY,
            asset=tx.counter_asset.upper(),
            amount=tx.counter_amount,
            rub_value=rub_value,
            fee_rub=ZERO,
            rate_source=buy_source,
            external_id=tx.external_id + ":buy" if tx.external_id else "",
        )
        return [sell, buy]
