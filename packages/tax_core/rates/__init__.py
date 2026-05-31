"""Источники курсов валют и котировок."""
from __future__ import annotations

from tax_core.rates.cbr import RateProvider, StaticRateProvider

__all__ = ["RateProvider", "StaticRateProvider"]
