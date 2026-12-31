import numpy as np
import pandas as pd

from pipeline import config, generate_data

BASE_ROWS_PER_MONTH = 244  # 24 revenue + 24 cost of goods sold + 196 operating expense combinations
MONTHS = 36


def test_generation_is_deterministic():
    actuals_1, budget_1 = generate_data.generate_synthetic_data(seed=7)
    actuals_2, budget_2 = generate_data.generate_synthetic_data(seed=7)
    pd.testing.assert_frame_equal(actuals_1, actuals_2)
    pd.testing.assert_frame_equal(budget_1, budget_2)


def test_different_seed_changes_the_data():
    actuals_1, _ = generate_data.generate_synthetic_data(seed=7)
    actuals_2, _ = generate_data.generate_synthetic_data(seed=8)
    assert actuals_1["amount"].sum() != actuals_2["amount"].sum()


def test_base_tables_have_one_row_per_combination_and_month():
    actual, budget = generate_data.generate_base_tables(np.random.default_rng(1))
    expected = BASE_ROWS_PER_MONTH * MONTHS
    assert len(actual) == expected
    assert len(budget) == expected
    key = ["transaction_date", "cost_center_code", "region", "account_name"]
    assert not actual.duplicated(subset=key).any()


def test_base_tables_only_use_reference_data():
    actual, budget = generate_data.generate_base_tables(np.random.default_rng(1))
    assert set(actual["cost_center_code"]) <= {code for code, *_ in config.COST_CENTERS}
    assert set(actual["account_name"]) <= {name for name, _ in config.ACCOUNTS}
    assert set(actual["region"]) <= set(config.REGIONS)
    assert set(budget["account_name"]) <= {name for name, _ in config.ACCOUNTS}


def test_base_amounts_are_non_negative():
    actual, budget = generate_data.generate_base_tables(np.random.default_rng(1))
    assert (actual["amount"] >= 0).all()
    assert (budget["budget_amount"] >= 0).all()


def test_budget_covers_every_month_of_the_period():
    _, budget = generate_data.generate_synthetic_data()
    periods = set(zip(budget["fiscal_year"], budget["fiscal_period"]))
    assert len(periods) == MONTHS


def test_injected_issues_match_the_documented_counts():
    actuals, budget = generate_data.generate_synthetic_data()
    base_rows = BASE_ROWS_PER_MONTH * MONTHS
    assert len(actuals) == base_rows + 15                              # 15 duplicates
    assert actuals["amount"].isna().sum() == 5
    assert (actuals["cost_center_code"] == "CC9999").sum() == 3
    assert budget["budget_amount"].isna().sum() == 3
