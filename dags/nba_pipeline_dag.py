"""
NBA Pipeline DAG
----------------
Orchestrates the full NBA data pipeline daily at 8am ET (13:00 UTC):
  1. ingest         — pulls from NBA API → GCS → BigQuery nba_raw.*
  2. dbt_transform  — runs dbt models and tests (nba_staging.*, nba_marts.*)
  3. dashboard      — builds HTML dashboard and uploads to GCS

Each step maps to a flag in run_pipeline.py so individual steps
can be re-run independently from the Airflow UI.
"""

from datetime import datetime, timedelta

from airflow import DAG
from airflow.operators.bash import BashOperator


# ---------------------------------------------------------------------------
# Default arguments shared across all tasks
# ---------------------------------------------------------------------------
default_args = {
    "owner": "airflow",
    "retries": 1,
    "retry_delay": timedelta(minutes=5),
    "email_on_failure": False,
}

# ---------------------------------------------------------------------------
# Pipeline root — run_pipeline.py lives one level above the dags/ folder
# ---------------------------------------------------------------------------
PIPELINE_ROOT = "/opt/airflow/nba-pipeline"
PIPELINE_SCRIPT = f"{PIPELINE_ROOT}/run_pipeline.py"

# ---------------------------------------------------------------------------
# DAG definition
# ---------------------------------------------------------------------------
with DAG(
    dag_id="nba_pipeline",
    description="Daily NBA stats ingestion → dbt transforms → dashboard",
    default_args=default_args,
    schedule_interval="0 13 * * *",   # 08:00 ET / 13:00 UTC
    start_date=datetime(2025, 1, 1),
    catchup=False,
    tags=["nba", "gcp", "dbt"],
    doc_md="""
## NBA Pipeline DAG

Runs the full NBA data engineering pipeline once a day at **8am ET**.

### Steps
| Task | What it does |
|------|--------------|
| `ingest` | Calls NBA Stats API for player stats, drive stats, and lineup data; loads raw tables into BigQuery `nba_raw.*` |
| `dbt_transform` | Runs `dbt run` then `dbt test` inside `nba-pipeline/dbt/`; builds `nba_staging.*` and `nba_marts.*` |
| `dashboard` | Queries `nba_marts.mart_pg_lineup_efficiency`, renders an HTML dashboard, and uploads it to GCS |

### Re-running a single step
Click the task in the Grid/Graph view → **Clear** to re-run just that step
without re-running upstream tasks (Airflow will respect the dependency
order if downstream tasks already succeeded).

### Environment
All GCP credentials and environment variables are loaded from the `.env`
file mounted at `{PIPELINE_ROOT}/.env` (or via Docker env vars in Cloud Run).
""",
) as dag:

    # ── Task 1: Ingestion ────────────────────────────────────────────────────
    ingest = BashOperator(
        task_id="ingest",
        bash_command=f"python {PIPELINE_SCRIPT} --ingest",
        env={
            # Ensure dbt can locate the project dir if invoked transitively
            "PIPELINE_ROOT": PIPELINE_ROOT,
        },
        append_env=True,   # inherit the rest of the container's environment
        doc_md="Pulls NBA API data (player stats, drive stats, lineups) into BigQuery nba_raw.*",
    )

    # ── Task 2: dbt transform ────────────────────────────────────────────────
    dbt_transform = BashOperator(
        task_id="dbt_transform",
        bash_command=f"python {PIPELINE_SCRIPT} --dbt",
        env={
            "PIPELINE_ROOT": PIPELINE_ROOT,
            # run_pipeline.py changes cwd into dbt/ before calling dbt CLI,
            # but setting DBT_PROJECT_DIR is a belt-and-suspenders safety net
            "DBT_PROJECT_DIR": f"{PIPELINE_ROOT}/dbt",
        },
        append_env=True,
        doc_md="Runs `dbt run` + `dbt test` to build nba_staging.* and nba_marts.* tables",
    )

    # ── Task 3: Dashboard ────────────────────────────────────────────────────
    dashboard = BashOperator(
        task_id="dashboard",
        bash_command=f"python {PIPELINE_SCRIPT} --dashboard",
        env={
            "PIPELINE_ROOT": PIPELINE_ROOT,
            # Force cloud-mode so dashboard uploads to GCS instead of
            # trying to open a browser inside the container
            "CLOUD_RUN_JOB": "airflow",
        },
        append_env=True,
        doc_md="Builds mart_pg_lineup_efficiency HTML dashboard and saves it to GCS",
    )

    # ── Dependencies ─────────────────────────────────────────────────────────
    ingest >> dbt_transform >> dashboard
