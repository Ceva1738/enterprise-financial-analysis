import pandas as pd
import pytest

from pipeline import validate


def _actuals(rows):
    base = {"transaction_date": pd.Timestamp("2024-03-31"), "cost_center_code": "CC1001",
            "region": "Europe", "account_name": "Product Sales", "amount": 100.0}
    return pd.DataFrame([{**base, **row} for row in rows])


def test_require_columns_raises_when_a_column_is_missing():
    df = pd.DataFrame({"transaction_date": ["2024-01-31"], "amount": ["1"]})
    with pytest.raises(validate.MissingColumnsError, match="cost_center_code"):
        validate.require_columns(df, validate.ACTUALS_REQUIRED_COLUMNS, "actuals.csv")


def test_valid_row_is_kept():
    valid, rejected = validate.validate_actuals(_actuals([{}]))
    assert len(valid) == 1
    assert rejected.empty


def test_missing_amount_is_rejected_with_reason():
    valid, rejected = validate.validate_actuals(_actuals([{"amount": None}]))
    assert valid.empty
    assert rejected["rejection_reason"].iloc[0] == "missing or non-numeric amount"


def test_negative_amount_is_rejected():
    _, rejected = validate.validate_actuals(_actuals([{"amount": -5.0}]))
    assert rejected["rejection_reason"].iloc[0] == "negative amount"


def test_unknown_cost_center_is_rejected():
    _, rejected = validate.validate_actuals(_actuals([{"cost_center_code": "CC9999"}]))
    assert rejected["rejection_reason"].iloc[0] == "unknown cost center"


def test_exact_duplicate_keeps_first_row_and_rejects_second():
    valid, rejected = validate.validate_actuals(_actuals([{}, {}]))
    assert len(valid) == 1
    assert rejected["rejection_reason"].iloc[0] == "duplicate record"


def test_duplicate_check_ignores_rows_already_rejected():
    """If the first copy is invalid, the second valid copy must not be rejected as a duplicate."""
    valid, rejected = validate.validate_actuals(_actuals([{"amount": None}, {"amount": 100.0}]))
    assert len(valid) == 1
    assert rejected["rejection_reason"].iloc[0] == "missing or non-numeric amount"


def test_budget_missing_amount_is_rejected():
    budget = pd.DataFrame([{
        "transaction_date": pd.Timestamp("2024-03-31"), "cost_center_code": "CC1001",
        "region": "Europe", "account_name": "Product Sales", "budget_amount": None,
    }])
    valid, rejected = validate.validate_budget(budget)
    assert valid.empty
    assert rejected["rejection_reason"].iloc[0] == "missing or non-numeric budget amount"

def test_nonfinite_actual_and_budget_amounts_rejected():
    actuals = _actuals([{"amount": float("inf")}])
    valid, rejected = validate.validate_actuals(actuals)
    assert valid.empty
    assert "non-finite amount" in rejected["rejection_reason"].iloc[0]
    budget = actuals.rename(columns={"amount": "budget_amount"})
    valid, rejected = validate.validate_budget(budget)
    assert valid.empty
    assert "non-finite budget amount" in rejected["rejection_reason"].iloc[0]


def test_actual_outside_reporting_years_is_rejected():
    valid, rejected = validate.validate_actuals(_actuals([{"transaction_date": pd.Timestamp("2026-01-31")}]))
    assert valid.empty
    assert "outside the reporting years" in rejected["rejection_reason"].iloc[0]
