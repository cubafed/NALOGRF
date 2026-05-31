"""Оркестрация расчёта за год: нормализованные операции → YearResult."""
from __future__ import annotations

from collections.abc import Iterable
from decimal import Decimal

from tax_core.engine.fifo import FifoLedger
from tax_core.models.lot import DisposalResult
from tax_core.models.result import YearResult
from tax_core.models.transaction import ACQUISITION_TYPES, DISPOSAL_TYPES, NormalizedTx
from tax_core.money import ZERO
from tax_core.rules import get_rules


def calculate_year(
    year: int,
    txs: Iterable[NormalizedTx],
    *,
    used_threshold_rub: Decimal = ZERO,
    opening_ledger: FifoLedger | None = None,
) -> YearResult:
    """Посчитать налоговую базу и НДФЛ за год по операциям с криптой.

    txs — нормализованные операции (уже оценены в рублях), обрабатываются в
    хронологическом порядке. `opening_ledger` передаёт остатки лотов с прошлого
    года. `used_threshold_rub` — порог 13%, занятый прочими доходами.
    """
    rules = get_rules(year)
    ledger = opening_ledger or FifoLedger()

    disposals: list[DisposalResult] = []
    warnings: list[str] = []

    for tx in sorted(txs, key=lambda t: t.ts):
        if tx.type in ACQUISITION_TYPES:
            ledger.acquire(tx.asset, tx.amount, tx.rub_value, tx.ts)
        elif tx.type in DISPOSAL_TYPES:
            result = ledger.dispose(
                tx.asset, tx.amount, tx.rub_value, tx.ts, fee_rub=tx.fee_rub
            )
            disposals.append(result)
            warnings.extend(result.warnings)
        # TRANSFER/DEPOSIT/WITHDRAWAL/FEE — дохода в этом скелете не формируют.

    proceeds = sum((d.proceeds_rub for d in disposals), ZERO)
    cost = sum((d.cost_rub for d in disposals), ZERO)
    fees = sum((d.fee_rub for d in disposals), ZERO)
    financial_result = proceeds - cost - fees
    tax_base = financial_result if financial_result > 0 else ZERO
    tax = rules.compute_tax(tax_base, used_threshold_rub)

    return YearResult(
        year=year,
        proceeds_rub=proceeds,
        cost_rub=cost,
        fees_rub=fees,
        financial_result_rub=financial_result,
        tax_base_rub=tax_base,
        tax_rub=tax,
        disposals=tuple(disposals),
        remaining_lots=tuple(ledger.remaining_lots()),
        warnings=tuple(warnings),
    )
