import math

import pytest

from pipeline import metrics


def test_revenue_above_budget_is_favorable():
    assert metrics.favorable_variance("Revenue", actual=120, budget=100) == 20


def test_cost_below_budget_is_favorable():
    assert metrics.favorable_variance("Operating Expense", actual=80, budget=100) == 20


def test_cost_above_budget_is_unfavorable():
    assert metrics.favorable_variance("Cost of Goods Sold", actual=110, budget=100) == -10


def test_safe_divide_returns_nan_for_zero_denominator():
    assert math.isnan(metrics.safe_divide(10, 0))


def test_operating_profit_is_revenue_less_costs():
    assert metrics.operating_profit(1000, 400, 350) == pytest.approx(250)
    assert metrics.gross_profit(1000, 400) == 600
