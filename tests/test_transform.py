import pandas as pd

from pipeline import config, transform, validate


def test_standardize_actuals_trims_and_canonicalizes_labels():
    raw = pd.DataFrame({
        "transaction_date": ["2024-03-31"],
        "cost_center_code": [" cc1001 "],
        "region": ["  europe "],
        "account_name": [" MATERIALS "],
        "amount": ["1234.50"],
    })
    clean = transform.standardize_actuals(raw)
    assert clean.loc[0, "cost_center_code"] == "CC1001"
    assert clean.loc[0, "region"] == "Europe"
    assert clean.loc[0, "account_name"] == "Materials"
    assert clean.loc[0, "amount"] == 1234.50


def test_parse_dates_accepts_iso_and_us_formats_and_flags_bad_values():
    parsed = transform.parse_dates(pd.Series(["2024-03-31", "03/31/2024", "not a date"]))
    assert parsed.iloc[0] == pd.Timestamp("2024-03-31")
    assert parsed.iloc[1] == pd.Timestamp("2024-03-31")
    assert pd.isna(parsed.iloc[2])


def test_to_fiscal_month_end_rolls_mid_month_dates_forward():
    result = transform.to_fiscal_month_end(pd.Series([pd.Timestamp("2024-02-10")]))
    assert result.iloc[0] == pd.Timestamp("2024-02-29")  # leap year


def test_standardize_budget_builds_month_end_from_year_and_period():
    raw = pd.DataFrame({
        "fiscal_year": ["2025", "2025"], "fiscal_period": ["4", "13"],
        "cost_center_code": ["CC1001", "CC1001"], "region": ["Europe", "Europe"],
        "account_name": ["Product Sales", "Product Sales"], "budget_amount": ["10", "10"],
    })
    clean = transform.standardize_budget(raw)
    assert clean.loc[0, "transaction_date"] == pd.Timestamp("2025-04-30")
    assert pd.isna(clean.loc[1, "transaction_date"])  # period 13 is invalid


def test_dim_date_has_unique_keys_and_correct_quarters():
    dates = pd.Series(pd.to_datetime(["2024-02-29", "2024-05-31", "2024-02-29"]))
    dim_date = transform.build_dim_date(dates)
    assert list(dim_date["date_key"]) == [20240229, 20240531]
    assert list(dim_date["fiscal_quarter"]) == [1, 2]
    assert dim_date["date_key"].is_unique


def test_build_fact_sums_rows_that_share_a_grain():
    dims = transform.build_dimensions()
    clean = pd.DataFrame({
        "transaction_date": [pd.Timestamp("2024-03-31")] * 2,
        "cost_center_code": ["CC1001", "CC1001"],
        "region": ["Europe", "Europe"],
        "account_name": ["Product Sales", "Product Sales"],
        "amount": [100.0, 50.0],
    })
    fact = transform.build_fact(clean, "amount", dims)
    assert len(fact) == 1
    assert fact.loc[0, "amount"] == 150.0


def test_warehouse_tables_reconcile_with_validated_input():
    raw = pd.DataFrame({
        "transaction_date": ["2024-01-31", "2024-01-31", "2024-02-29"],
        "cost_center_code": ["CC1001", "CC1002", "CC1001"],
        "region": ["Europe", "Europe", "Europe"],
        "account_name": ["Product Sales", "Product Sales", "Materials"],
        "amount": [100.0, 200.0, 75.0],
    })
    valid, rejected = validate.validate_actuals(transform.standardize_actuals(raw))
    budget_valid = transform.standardize_budget(pd.DataFrame(columns=[
        "fiscal_year", "fiscal_period", "cost_center_code", "region", "account_name", "budget_amount"]))
    tables = transform.build_warehouse_tables(valid, budget_valid)
    assert rejected.empty
    assert tables["fact_actuals"]["amount"].sum() == 375.0
    assert len(tables["dim_cost_center"]) == len(config.COST_CENTERS)
    assert tables["fact_actuals"].duplicated(
        subset=["date_key", "cost_center_key", "region_key", "account_key"]).sum() == 0

def test_fractional_nonfinite_and_out_of_range_budget_periods_rejected():
    raw = pd.DataFrame({
        "fiscal_year": ["2025", "2025.5", "2025", "2026", "2025"],
        "fiscal_period": ["1.5", "1", "inf", "1", "1"],
        "cost_center_code": ["CC1001"] * 5,
        "region": ["Europe"] * 5,
        "account_name": ["Product Sales"] * 5,
        "budget_amount": ["10"] * 5,
    })
    clean = transform.standardize_budget(raw)
    assert clean["transaction_date"].iloc[:4].isna().all()
    assert clean["transaction_date"].iloc[4] == pd.Timestamp("2025-01-31")
