# Power Query refresh verification

## Finding

A Desktop refresh reported a cyclic reference at dimAccount. The saved source contains no such dependency. Opening a fresh copy of the current project and running Home > Refresh twice succeeded with the existing PostgreSQL source. The original failing session was unavailable and no trace identified a failing expression. A specific runtime cause remains unconfirmed. No M edits, credential resets, cache deletions or database rebuilds were needed.

## Dependency graph

Each row is an independent query. ServerName and DatabaseName are literal text parameters. The connector reads one public table per partition. Model relationships and DAX filters act after loading and do not create query references.

| Query | PostgreSQL navigation | Loaded rows |
|---|---|---:|
| dimAccount | public.dim_account | 9 |
| dimCostCenter | public.dim_cost_center | 11 |
| dimDate | public.dim_date | 36 |
| dimRegion | public.dim_region | 4 |
| factActuals | public.fact_actuals | 8,776 |
| factBudget | public.fact_budget | 8,781 |

```powerquery
let
    Source = PostgreSQL.Database(ServerName, DatabaseName),
    Data = Source{[Schema = "public", Item = "dim_account"]}[Data]
in
    Data
```

In this expression, [Data] selects a field from the navigation record. The local variable Data receives the result. The quoted item name is literal text. Neither operation evaluates dimAccount recursively. Each import has the same path from two parameters to Source, then a navigation record, then the result. _Measures uses a separate empty #table with no dependencies.

## Results

On Desktop 2.161, both full refreshes returned ready partitions. Independent SQL matched DAX for 2023–2025. FY2025 revenue was $345,595,550.34, expenses $295,863,213.50, operating profit $49,732,336.84 and expense budget $292,471,181.33. The executive dashboard showed $345.6M, $295.9M, $49.7M, 45.8% gross margin and 14.4% operating margin.

## Regression and recurrence

Run python -m pytest -q tests/test_query_dependencies.py. The tests enforce literal shared parameters and the complete independent import shape, including the partition name and navigation target. They deliberately reject changes to that structure for review. They do not parse arbitrary M or diagnose runtime engine state.

If the error recurs, retain the exact error details and the unsaved Advanced Editor expression from the failing query. Check View > Query Dependencies in Power Query Editor. Preserve pending edits separately before closing, reopen the saved PBIP and run a full refresh. Compare the failing expression with the saved partition before editing anything.
