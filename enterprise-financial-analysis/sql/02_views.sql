-- 02_views.sql
-- Reporting views. Power BI and analysis queries read from these instead of the raw facts.

-- Budget vs actual at the finest grain. A FULL OUTER JOIN keeps rows that exist on only one side.
-- favorable_variance uses one convention for every account: positive = favorable.
--   Revenue:  actual - budget   (earning more than planned is favorable)
--   Costs:    budget - actual   (spending less than planned is favorable)
CREATE VIEW vw_budget_vs_actual AS
SELECT
    COALESCE(a.date_key, b.date_key)                                  AS date_key,
    d.full_date,
    d.fiscal_year,
    d.fiscal_period,
    d.fiscal_quarter,
    cc.cost_center_code,
    cc.cost_center_name,
    cc.department,
    cc.business_unit,
    r.region_name,
    ac.account_name,
    ac.account_category,
    COALESCE(a.amount, 0)                                             AS actual_amount,
    COALESCE(b.budget_amount, 0)                                      AS budget_amount,
    COALESCE(a.amount, 0) - COALESCE(b.budget_amount, 0)              AS raw_variance,
    CASE
        WHEN ac.account_category = 'Revenue'
            THEN COALESCE(a.amount, 0) - COALESCE(b.budget_amount, 0)
        ELSE COALESCE(b.budget_amount, 0) - COALESCE(a.amount, 0)
    END                                                               AS favorable_variance
FROM fact_actuals AS a
FULL OUTER JOIN fact_budget AS b
    ON  a.date_key        = b.date_key
    AND a.cost_center_key = b.cost_center_key
    AND a.region_key      = b.region_key
    AND a.account_key     = b.account_key
JOIN dim_date        AS d  ON d.date_key        = COALESCE(a.date_key, b.date_key)
JOIN dim_cost_center AS cc ON cc.cost_center_key = COALESCE(a.cost_center_key, b.cost_center_key)
JOIN dim_region      AS r  ON r.region_key      = COALESCE(a.region_key, b.region_key)
JOIN dim_account     AS ac ON ac.account_key    = COALESCE(a.account_key, b.account_key);

-- Monthly profit and loss by business unit. Gross and operating profit are derived here,
-- so every report uses the same definition.
CREATE VIEW vw_monthly_pnl AS
SELECT
    x.fiscal_year,
    x.fiscal_period,
    x.business_unit,
    x.revenue,
    x.cost_of_goods_sold,
    x.operating_expenses,
    x.revenue - x.cost_of_goods_sold                          AS gross_profit,
    x.revenue - x.cost_of_goods_sold - x.operating_expenses   AS operating_profit
FROM (
    SELECT
        d.fiscal_year,
        d.fiscal_period,
        cc.business_unit,
        COALESCE(SUM(CASE WHEN ac.account_category = 'Revenue' THEN f.amount END), 0)              AS revenue,
        COALESCE(SUM(CASE WHEN ac.account_category = 'Cost of Goods Sold' THEN f.amount END), 0)  AS cost_of_goods_sold,
        COALESCE(SUM(CASE WHEN ac.account_category = 'Operating Expense' THEN f.amount END), 0)   AS operating_expenses
    FROM fact_actuals AS f
    JOIN dim_date        AS d  ON d.date_key        = f.date_key
    JOIN dim_cost_center AS cc ON cc.cost_center_key = f.cost_center_key
    JOIN dim_account     AS ac ON ac.account_key    = f.account_key
    GROUP BY d.fiscal_year, d.fiscal_period, cc.business_unit
) AS x;
