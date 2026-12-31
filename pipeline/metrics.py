"""Financial calculation helpers used for reconciliation and tests.

Sign convention: every amount is stored as a positive number. Profit and variance
direction come from the account category, not from the sign of the amount.
"""
from __future__ import annotations

import math

from pipeline.config import REVENUE


def favorable_variance(category: str, actual: float, budget: float) -> float:
    """Positive result means favorable. Revenue above budget and costs below budget are favorable."""
    if category == REVENUE:
        return actual - budget
    return budget - actual


def safe_divide(numerator: float, denominator: float) -> float:
    """Divide, returning NaN instead of raising when the denominator is zero."""
    if denominator == 0:
        return math.nan
    return numerator / denominator


def gross_profit(revenue: float, cost_of_goods_sold: float) -> float:
    return revenue - cost_of_goods_sold


def operating_profit(revenue: float, cost_of_goods_sold: float, operating_expenses: float) -> float:
    return revenue - cost_of_goods_sold - operating_expenses
