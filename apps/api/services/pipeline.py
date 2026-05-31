"""Import → normalize → calculate pipeline."""
from __future__ import annotations

import json
from datetime import date, datetime

from sqlalchemy.orm import Session

from apps.api.config import CBR_CACHE_DIR
from apps.api.db.models import CalculationResult, Project, Transaction
from apps.api.services.serializers import year_result_to_dict
from tax_core.engine.calculator import calculate_year
from tax_core.importers import parse_binance_csv, parse_bybit_csv, parse_okx_csv
from tax_core.models.raw import RawTransaction
from tax_core.models.transaction import NormalizedTx, TxType
from tax_core.money import D
from tax_core.normalizer import Normalizer
from tax_core.rates.cbr import CbrRateProvider

EXCHANGE_PARSERS = {
    "binance": parse_binance_csv,
    "bybit": parse_bybit_csv,
    "okx": parse_okx_csv,
}

# Fallback rates for offline/dev when CBR unavailable
DEFAULT_USD_RUB = D("90")
DEFAULT_BTC_RUB = D("9000000")
DEFAULT_ETH_RUB = D("300000")

# Демо-котировки по датам (офлайн): buy дешевле, sell дороже → видна прибыль в тестах
_OFFLINE_PRICES: dict[tuple[str, date], Decimal] = {
    ("BTC", date(2025, 1, 5)): D("8000000"),
    ("BTC", date(2025, 1, 15)): D("9500000"),
    ("ETH", date(2025, 2, 1)): D("280000"),
    ("ETH", date(2025, 2, 20)): D("350000"),
    ("ETH", date(2025, 3, 1)): D("320000"),
}


def _build_normalizer(use_live_rates: bool = False) -> Normalizer:
    if use_live_rates:
        return Normalizer(
            cbr=CbrRateProvider(cache_dir=CBR_CACHE_DIR),
            quotes=_OfflineQuoteProvider(),
        )
    return Normalizer(
        cbr=_OfflineRateProvider(),
        quotes=_OfflineQuoteProvider(),
    )


class _OfflineRateProvider:
    """Static USD/EUR/RUB for dev without network."""

    def rate_to_rub(self, currency: str, on: date) -> D:
        cur = currency.upper()
        if cur == "RUB":
            return D("1")
        if cur in ("USD", "USDT", "USDC"):
            return DEFAULT_USD_RUB
        if cur == "EUR":
            return D("100")
        raise LookupError(f"нет оффлайн-курса {currency}")


class _OfflineQuoteProvider:
    """Static crypto prices for dev without network."""

    def price_rub(self, asset: str, on: date) -> D:
        asset = asset.upper()
        exact = _OFFLINE_PRICES.get((asset, on))
        if exact is not None:
            return exact
        if asset == "BTC":
            return DEFAULT_BTC_RUB
        if asset == "ETH":
            return DEFAULT_ETH_RUB
        if asset in ("BNB", "SOL", "DOT"):
            return D("10000")
        raise LookupError(f"нет оффлайн-котировки {asset}")


def parse_csv(content: bytes, exchange: str) -> list[RawTransaction]:
    parser = EXCHANGE_PARSERS.get(exchange.lower())
    if parser is None:
        raise ValueError(f"неизвестная биржа: {exchange!r}. Доступны: {list(EXCHANGE_PARSERS)}")
    return parser(content)


def import_csv(
    db: Session,
    project: Project,
    content: bytes,
    exchange: str,
    *,
    use_live_rates: bool = False,
    replace: bool = False,
) -> tuple[int, int, int]:
    if replace:
        db.query(Transaction).filter(Transaction.project_id == project.id).delete()
        db.query(CalculationResult).filter(CalculationResult.project_id == project.id).delete()
        db.commit()

    raws = parse_csv(content, exchange)
    if not raws:
        raise ValueError(
            "CSV не распознан: 0 строк. Проверьте формат файла и выбранную биржу "
            "(файл sample_binance_2025.csv → биржа Binance)."
        )
    normalizer = _build_normalizer(use_live_rates=use_live_rates)
    normalized = normalizer.normalize(raws)

    existing_rows = (
        db.query(Transaction.external_id)
        .filter(Transaction.project_id == project.id, Transaction.external_id != "")
        .all()
    )
    existing_ids = {row[0] for row in existing_rows}

    imported = 0
    skipped = 0
    for tx in normalized:
        if tx.external_id and tx.external_id in existing_ids:
            skipped += 1
            continue
        db.add(_tx_to_orm(project.id, tx))
        if tx.external_id:
            existing_ids.add(tx.external_id)
        imported += 1

    db.commit()
    return imported, skipped, len(raws)


def _tx_to_orm(project_id: int, tx: NormalizedTx) -> Transaction:
    return Transaction(
        project_id=project_id,
        ts=tx.ts,
        type=tx.type.value,
        asset=tx.asset,
        amount=str(tx.amount),
        rub_value=str(tx.rub_value),
        fee_rub=str(tx.fee_rub),
        rate_source=tx.rate_source,
        external_id=tx.external_id,
    )


def _orm_to_normalized(row: Transaction) -> NormalizedTx:
    return NormalizedTx(
        ts=row.ts,
        type=TxType(row.type),
        asset=row.asset,
        amount=D(row.amount),
        rub_value=D(row.rub_value),
        fee_rub=D(row.fee_rub),
        rate_source=row.rate_source,
        external_id=row.external_id,
    )


def list_transactions(db: Session, project_id: int) -> list[Transaction]:
    return (
        db.query(Transaction)
        .filter(Transaction.project_id == project_id)
        .order_by(Transaction.ts, Transaction.id)
        .all()
    )


def patch_transaction(
    db: Session,
    row: Transaction,
    *,
    type_: str | None = None,
    rub_value: str | None = None,
) -> Transaction:
    if type_ is not None:
        row.type = type_
    if rub_value is not None:
        row.rub_value = rub_value
    db.commit()
    db.refresh(row)
    return row


def calculate_project(db: Session, project: Project) -> CalculationResult:
    rows = list_transactions(db, project.id)
    txs = [_orm_to_normalized(r) for r in rows]
    result = calculate_year(
        project.year,
        txs,
        used_threshold_rub=D(project.used_threshold_rub),
    )
    payload = year_result_to_dict(result, calculated_at=datetime.now())
    record = CalculationResult(
        project_id=project.id,
        payload_json=json.dumps(payload, ensure_ascii=False),
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


def get_latest_result(db: Session, project_id: int) -> CalculationResult | None:
    return (
        db.query(CalculationResult)
        .filter(CalculationResult.project_id == project_id)
        .order_by(CalculationResult.calculated_at.desc())
        .first()
    )
