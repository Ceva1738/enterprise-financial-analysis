# Local deployment and verification

Synthetic source data -> Python ETL -> PostgreSQL -> Power BI semantic model -> DAX measures -> report pages.

## Deploy

Requires PostgreSQL running locally and `pip install -r requirements.txt`. From the repository folder:

```powershell
python scripts/deploy_local.py
```

You are asked for the `postgres` password and to choose passwords for `finance_user` and the Power BI user. Nothing is stored or printed. The script creates only `finance_portfolio` and `finance_portfolio_test`, never drops a database and never opens any other one (such as `data_analytics`). Running it again is safe. Results go to `logs/deployment_report.json`.

`finance_user` owns the two databases and runs the ETL. `finance_powerbi_reader` can only read.

## Connect Power BI

1. Open the `.pbip` file under `powerbi/` in Power BI Desktop and select **Refresh**.
2. Choose **Database** authentication (not Windows). User `finance_powerbi_reader`, with the password you chose.
3. Server parameter: `localhost`.

## What is verified, and how

| Layer | How it is checked |
|---|---|
| Source and ETL | Unit tests and an independent reconciliation |
| Warehouse | Row counts, grain, foreign keys, control totals against the CSV, read-only permissions |
| Integration | All tests against the `_test` database, none skipped |
| Model, DAX and report pages | `scripts/offline_preview.py` builds a temporary copy that reads CSV exports, for checking in Desktop without credentials. |
| **Power BI to PostgreSQL connection** | Verified locally. Enter your own database-specific credentials in Desktop. |

## Troubleshooting

| Symptom | Cause and fix |
|---|---|
| `Wrong password for PostgreSQL user` | Use the password chosen when PostgreSQL was installed. The script never stores it. |
| `Cannot reach PostgreSQL` | Start the service (`Get-Service postgresql*`), or pass `--port`. |
| Power BI says it cannot connect using encryption | A local server has no TLS. Choose **OK** to connect unencrypted (localhost only). |
| `The key didn't match any rows in the table` on every query | Power BI signed in as a user that cannot see these tables, often one saved earlier for `localhost`. File > Options and settings > Data source settings > select the PostgreSQL source > **Clear permissions**, then Refresh and sign in with **Database** as `finance_powerbi_reader`. |
| The same error in a second project after fixing the first | The sign-in was saved for the whole server (`localhost:5432`), so every database reuses it. Clear that entry, and when Power BI asks again, choose the level that includes the database name (`localhost:5432;<database>`). |
| Power BI rejects the password | File > Options and settings > Data source settings > Edit permissions, then re-enter it. |
| Forgot a database user password | Run the script again with `--reset-passwords`. |

## Why this failed before, and the pattern for new projects

Three gaps let a project look finished while it did not work:

1. **No deployment step.** The repository had SQL and a pipeline, but nothing created the database or roles on a fresh machine.
2. **Integration tests skipped silently.** Without a database they reported "skipped", which is easy to read as "passed". The deploy script fails if any test is skipped.
3. **Power BI was only checked statically.** Files can pass schema and binding tests and still open blank or show wrong numbers. Only rendering with data catches that.

For a new project: copy `scripts/pg_admin.py` and `scripts/offline_preview.py`, adapt `scripts/deploy_local.py`, run the script in CI, and render the report once with `offline_preview.py` before calling it done.
