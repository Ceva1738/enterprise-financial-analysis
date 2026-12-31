-- 03_analysis_queries.sql
-- Practical financial questions answered with SQL. Each statement is independent.
-- Statements are separated by semicolons so tests can run each one.

-- Q1. Annual P&L and gross margin by fiscal year (CTE over the monthly P&L view).
WITH annual AS (
    SELECT
        fiscal_year,
        SUM(revenue)              AS revenue,
        SUM(cost_of_goods_sold)   AS cost_of_goods_sold,
        SUM(operating_expenses)   AS operating_expenses,
        SUM(gross_profit)         AS gross_profit,
        SUM(operating_profit)     AS operating_profit
    FROM vw_monthly_pnl
    GROUP BY fiscal_year
)
SELECT
    fiscal_year,
    revenue,
    gross_profit,
    operating_profit,
    ROUND(100.0 * gross_profit / NULLIF(revenue, 0), 2)     AS gross_margin_pct,
    ROUND(100.0 * operating_profit / NULLIF(revenue, 0), 2) AS operating_margin_pct
FROM annual
ORDER BY fiscal_year;

-- Q2. Which departments are over or under operating-expense budget in FY2025?
SELECT
    department,
    SUM(CASE WHEN account_category = 'Operating Expense' THEN actual_amount END) AS opex_actual,
    SUM(CASE WHEN account_category = 'Operating Expense' THEN budget_amount END) AS opex_budget,
    SUM(CASE WHEN account_category = 'Operating Expense' THEN favorable_variance END) AS opex_favorable_variance,
    CASE
        WHEN SUM(CASE WHEN account_category = 'Operating Expense' THEN favorable_variance END) < 0
            THEN 'Over budget'
        ELSE 'Within budget'
    END AS status
FROM vw_budget_vs_actual
WHERE fiscal_year = 2025
GROUP BY department
ORDER BY opex_favorable_variance;

-- Q3. Revenue growth by region, year over year (LAG window function).
WITH region_year AS (
    SELECT
        r.region_name,
        d.fiscal_year,
        SUM(f.amount) AS revenue
    FROM fact_actuals AS f
    JOIN dim_region   AS r  ON r.region_key   = f.region_key
    JOIN dim_date     AS d  ON d.date_key     = f.date_key
    JOIN dim_account  AS ac ON ac.account_key = f.account_key
    WHERE ac.account_category = 'Revenue'
    GROUP BY r.region_name, d.fiscal_year
),
with_prior AS (
    SELECT
        region_name,
        fiscal_year,
        revenue,
        LAG(revenue) OVER (PARTITION BY region_name ORDER BY fiscal_year) AS prior_year_revenue
    FROM region_year
)
SELECT
    region_name,
    fiscal_year,
    revenue,
    prior_year_revenue,
    ROUND(100.0 * (revenue - prior_year_revenue) / NULLIF(prior_year_revenue, 0), 2) AS yoy_growth_pct
FROM with_prior
ORDER BY region_name, fiscal_year;

-- Q4. Share of FY2025 operating expense by account (window function over an aggregate).
SELECT
    ac.account_name,
    SUM(f.amount) AS expense_amount,
    ROUND(100.0 * SUM(f.amount) / SUM(SUM(f.amount)) OVER (), 2) AS share_of_opex_pct
FROM fact_actuals AS f
JOIN dim_account AS ac ON ac.account_key = f.account_key
JOIN dim_date    AS d  ON d.date_key     = f.date_key
WHERE ac.account_category = 'Operating Expense'
  AND d.fiscal_year = 2025
GROUP BY ac.account_name
ORDER BY expense_amount DESC;

-- Q5. Months with operating expenses above budget, largest overrun first.
WITH monthly_opex AS (
    SELECT
        fiscal_year,
        fiscal_period,
        SUM(actual_amount) AS actual_opex,
        SUM(budget_amount) AS budget_opex
    FROM vw_budget_vs_actual
    WHERE account_category = 'Operating Expense'
    GROUP BY fiscal_year, fiscal_period
)
SELECT
    fiscal_year,
    fiscal_period,
    actual_opex,
    budget_opex,
    actual_opex - budget_opex AS overrun,
    CASE WHEN actual_opex > budget_opex THEN 'Over budget' ELSE 'Within budget' END AS status
FROM monthly_opex
WHERE actual_opex > budget_opex
ORDER BY overrun DESC
LIMIT 10;

-- Q6. Budget utilization by business unit, FY2025 (actual cost as a share of budget).
SELECT
    business_unit,
    SUM(CASE WHEN account_category <> 'Revenue' THEN actual_amount END) AS cost_actual,
    SUM(CASE WHEN account_category <> 'Revenue' THEN budget_amount END) AS cost_budget,
    ROUND(
        100.0 * SUM(CASE WHEN account_category <> 'Revenue' THEN actual_amount END)
        / NULLIF(SUM(CASE WHEN account_category <> 'Revenue' THEN budget_amount END), 0),
        2
    ) AS budget_utilization_pct
FROM vw_budget_vs_actual
WHERE fiscal_year = 2025
GROUP BY business_unit
ORDER BY budget_utilization_pct DESC;
