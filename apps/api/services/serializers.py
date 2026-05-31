"""Serialize tax_core domain objects to JSON-friendly dicts."""
from __future__ import annotations

from datetime import datetime

from tax_core.models.lot import ConsumedLot, DisposalResult, Lot
from tax_core.models.result import YearResult
from tax_core.models.transaction import NormalizedTx


def decimal_str(value: object) -> str:
    return str(value)


def tx_to_dict(tx: NormalizedTx) -> dict[str, object]:
    return {
        "ts": tx.ts.isoformat(),
        "type": tx.type.value,
        "asset": tx.asset,
        "amount": decimal_str(tx.amount),
        "rub_value": decimal_str(tx.rub_value),
        "fee_rub": decimal_str(tx.fee_rub),
        "rate_source": tx.rate_source,
        "external_id": tx.external_id,
    }


def year_result_to_dict(result: YearResult, *, calculated_at: datetime | None = None) -> dict:
    def disposal(d: DisposalResult) -> dict:
        return {
            "asset": d.asset,
            "ts": d.ts.isoformat(),
            "amount": decimal_str(d.amount),
            "proceeds_rub": decimal_str(d.proceeds_rub),
            "cost_rub": decimal_str(d.cost_rub),
            "fee_rub": decimal_str(d.fee_rub),
            "gain_rub": decimal_str(d.gain_rub),
            "consumed": [consumed(c) for c in d.consumed],
            "warnings": list(d.warnings),
        }

    def consumed(c: ConsumedLot) -> dict:
        return {
            "acquired_at": c.acquired_at.isoformat(),
            "amount": decimal_str(c.amount),
            "cost_rub": decimal_str(c.cost_rub),
        }

    def lot_row(item: Lot) -> dict:
        return {
            "asset": item.asset,
            "amount": decimal_str(item.amount),
            "cost_rub": decimal_str(item.cost_rub),
            "acquired_at": item.acquired_at.isoformat(),
        }

    payload = {
        "year": result.year,
        "proceeds_rub": decimal_str(result.proceeds_rub),
        "cost_rub": decimal_str(result.cost_rub),
        "fees_rub": decimal_str(result.fees_rub),
        "financial_result_rub": decimal_str(result.financial_result_rub),
        "tax_base_rub": decimal_str(result.tax_base_rub),
        "tax_rub": decimal_str(result.tax_rub),
        "disposals": [disposal(d) for d in result.disposals],
        "remaining_lots": [lot_row(item) for item in result.remaining_lots],
        "warnings": list(result.warnings),
    }
    if calculated_at:
        payload["calculated_at"] = calculated_at.isoformat()
    return payload
