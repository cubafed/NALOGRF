"""Pydantic schemas for API."""
from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

SUPPORTED_TAX_YEARS = frozenset({2024, 2025})


class ProjectCreate(BaseModel):
    year: int = Field(ge=2000, le=2100)
    used_threshold_rub: str = "0"
    resident: bool = True

    @field_validator("year")
    @classmethod
    def validate_tax_year(cls, value: int) -> int:
        if value not in SUPPORTED_TAX_YEARS:
            years = ", ".join(str(y) for y in sorted(SUPPORTED_TAX_YEARS))
            raise ValueError(f"расчёт доступен только за {years} год")
        return value


class ProjectOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    year: int
    used_threshold_rub: str
    resident: bool
    created_at: datetime


class TransactionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int
    ts: datetime
    type: str
    asset: str
    amount: str
    rub_value: str
    fee_rub: str
    rate_source: str
    external_id: str


class TransactionPatch(BaseModel):
    type: str | None = None
    rub_value: str | None = None


class ImportResponse(BaseModel):
    imported: int
    skipped_duplicates: int
    parsed_rows: int = 0


class ConsumedLotOut(BaseModel):
    acquired_at: datetime
    amount: str
    cost_rub: str


class DisposalOut(BaseModel):
    asset: str
    ts: datetime
    amount: str
    proceeds_rub: str
    cost_rub: str
    fee_rub: str
    gain_rub: str
    consumed: list[ConsumedLotOut]
    warnings: list[str]


class LotOut(BaseModel):
    asset: str
    amount: str
    cost_rub: str
    acquired_at: datetime


class YearResultOut(BaseModel):
    year: int
    proceeds_rub: str
    cost_rub: str
    fees_rub: str
    financial_result_rub: str
    tax_base_rub: str
    tax_rub: str
    disposals: list[DisposalOut]
    remaining_lots: list[LotOut]
    warnings: list[str]
    calculated_at: datetime | None = None


class MessageOut(BaseModel):
    detail: str


class ErrorOut(BaseModel):
    detail: str
    extra: dict[str, Any] | None = None
