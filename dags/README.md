# NBA Pipeline DAG

## What the DAG does
`nba_pipeline_dag.py` runs the full NBA data pipeline daily at **8am ET** (13:00 UTC) with three sequential tasks: `ingest` (NBA API → GCS → BigQuery `nba_raw.*`), `dbt_transform` (`dbt run` + `dbt test` → `nba_staging.*` / `nba_marts.*`), and `dashboard` (builds the lineup-efficiency HTML report and uploads it to GCS). All three tasks call `run_pipeline.py` with a `--flag`, so you can also trigger each step independently from the Airflow UI.

## How to test locally with docker-compose
```bash
# 1. From the nba-pipeline/ folder, initialize the Airflow DB once
docker compose -f docker-compose-airflow.yml up airflow-init

# 2. Start webserver + scheduler
docker compose -f docker-compose-airflow.yml up

# 3. Open http://localhost:8080  (login: admin / admin)
#    Enable the nba_pipeline DAG and trigger a manual run.
```

## Airflow vs Cloud Scheduler

| Feature | Airflow (this DAG) | Cloud Scheduler |
|---|---|---|
| Task-level retries | Yes — each task retries independently | No — retries the entire job |
| Dependency tracking | Yes — DAG graph enforces order | No — it's a plain cron trigger |
| Visual DAG graph | Yes — Grid/Graph view in UI | No |
| Re-run a single step | Yes — clear one task from UI | No |
| Setup complexity | Higher (Docker or managed service) | Very low (one Cloud Console click) |

**Summary:** Cloud Scheduler is the right choice for simple one-shot jobs. Airflow is worth the overhead once you need per-task visibility, selective re-runs, and dependency guarantees — all of which matter as this pipeline grows.
