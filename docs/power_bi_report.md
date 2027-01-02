# Power BI Report Guide

The report has four pages. Each answers one set of business questions. Every page shares the same slicers, the same KPI card layout, and the same palette.

> Status: the project files are generated and validated statically. They have **not** been opened in Power BI Desktop. See [`power_bi_build_notes.md`](power_bi_build_notes.md) for what is verified and what remains.

## Shared design

| Element | Choice |
|---|---|
| Canvas | 1280 × 720, fit to page |
| Title | Text box at the top left of each page |
| Slicers | Top right. Fiscal year is on every page. The second slicer changes by page: region, department, or business unit. Year defaults to 2025 so YoY and YTD cards have a value; clear it to see all years. Slicers on the same field stay in sync across pages. |
| KPI cards | Top row, one measure per card, with a plain-English title |
| Palette | Deep Teal for primary series, Champagne and Sage for secondary series, Slate for neutral elements. Green and brick red mark favorable and unfavorable results. |
| Number format | Currency in millions (`$345.6M`), expense variance in thousands (`($8K)` style), negatives in parentheses, percentages to one decimal place |
| Navigation | Native page tabs. Button-based navigation is in the backlog. |

## Page 1: Executive Overview

**Questions answered**

- What revenue, expenses, and profit did the organization make, and how are they changing?
- Which business units generate the most revenue and profit?

| Visual | Type | Why this visual |
|---|---|---|
| Total Revenue, Revenue YoY Growth %, Total Expenses, Operating Profit, Gross Margin %, Operating Margin % | Six cards | Executives read headline numbers first. Cards give one number each with no chart to decode. |
| Monthly revenue and total expenses | Line chart | Time on the x-axis shows direction and seasonality. Two lines show whether revenue is outpacing spending. |
| Revenue and operating profit by business unit | Clustered column | Compares a few categories side by side. Shows that revenue size and profit margin tell different stories. |

## Page 2: Budget & Variance

**Questions answered**

- Are departments spending within budget?
- Where do the unfavorable variances come from?

| Visual | Type | Why this visual |
|---|---|---|
| Expense Budget, Actual Expenditure, Budget Variance, Budget Variance %, Budget Utilization % | Five cards | Shows the budget-versus-actual story in one row. |
| Expense budget vs actual by department | Clustered bar | Budget and actual bars sit next to each other, so overruns are visible at a glance. |
| Expense variance walk by department | Waterfall | Starts from zero and adds each department's variance, so the total and its contributors appear in one chart. Positive steps are favorable. |
| Monthly expense budget vs actual | Line chart | Shows whether overruns happen in particular months, such as the Q4 marketing campaigns. |
| Cost center budget performance | Table | Management needs exact numbers for each cost center. A table gives precise values for drill-down. |

**Conditional formatting** (green for favorable, brick red for unfavorable) is authored directly in the variance tables. Verify native rendering in Desktop.

## Page 3: Revenue & Profitability

**Questions answered**

- Which business units and regions drive revenue?
- Which segments are profitable, and which are not?

| Visual | Type | Why this visual |
|---|---|---|
| Total Revenue, Gross Profit, Operating Profit, Revenue Attainment % | Four cards | Headline profitability and target attainment. |
| Revenue by business unit | Clustered bar | Ranks units by size. Bars are easier to compare than a pie. |
| Revenue share by region | Donut | Shows each region's share of the whole. Four categories are few enough for a donut to stay readable. |
| Monthly gross and operating profit | Line chart | Shows profit trends over time and how the gap between gross and operating profit changes. |
| Business unit profitability | Table | Puts revenue, margins, contribution, and growth in one row per unit. |

## Page 4: Expense & Cost Center

**Questions answered**

- What are the largest cost categories?
- How do departments and cost centers compare with budget?

| Visual | Type | Why this visual |
|---|---|---|
| Total Expenses, Expense YoY Growth %, Operating Expenses, Budget Utilization % | Four cards | Headline spending, growth, and budget use. |
| Operating expenses by account | Clustered bar | Ranks cost categories so the largest are obvious. Revenue accounts drop out because the measure is blank for them. |
| Total expenses by department | Clustered bar | Compares departments. Operations includes cost of goods sold, so it is the largest. |
| Monthly total expenses | Line chart | Shows spending over time and whether it follows the seasonal pattern. |
| Cost center spending against budget | Table | Drill-down view with budget, actual, variance, and utilization for each cost center. |

## Insights from the synthetic dataset

These findings come from the synthetic dataset. They show how the analysis works. They are not results from a real company.

1. **Revenue was almost on target in FY2025, but two regions missed.** Revenue was $345.6M against a $346.3M plan (−$0.7M, 99.8% attainment). Latin America (86.4% attainment, −$5.6M) and Europe (92.4%, −$6.9M) fell short. North America (+$6.8M) and Asia Pacific (+$4.9M) offset most of it.
2. **Expenses exceeded budget in every year, FY2023 to FY2025.** Budget utilization was 101.8%, 101.9%, and 101.2%. FY2025 spending was $295.9M against a $292.5M budget, $3.4M over. A consistent small overrun points to a planning gap, not one bad quarter.
3. **Consumer Supply Chain drove the largest FY2025 overrun.** Its cost of goods sold ran $3.2M over budget, more than six times the Brand Marketing overspend ($0.5M). The Q4 marketing overspend is real, but it is not the largest driver in this dataset.
4. **Enterprise Services is the profit engine; Retail Partnerships is not profitable yet.** Enterprise Services earned a 39.5% operating margin in FY2025. Consumer Products earned 13.6%. Retail Partnerships lost 2.5% (−$1.8M) at the business-unit level.
5. **Revenue growth is slowing.** Year-over-year growth fell from 6.5% in FY2024 to 3.6% in FY2025, and operating margin dipped from 15.1% to 14.4%. Spending grew with revenue, so margin did not expand.

Business-unit margins exclude corporate shared costs (IT, Finance, HR), which carry no revenue and total −$15.3M in FY2025. Company-level operating profit includes them.
