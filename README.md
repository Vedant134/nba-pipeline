# NBA Drive Efficiency Pipeline

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![GCP](https://img.shields.io/badge/GCP-BigQuery%20%7C%20Cloud%20Run-4285F4?logo=googlecloud&logoColor=white)
![dbt](https://img.shields.io/badge/dbt-Core-FF694B?logo=dbt&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-green)

**End-to-end ELT pipeline on Google Cloud Platform that quantifies how a non-shooting big man affects a star point guard's driving efficiency in the NBA, using Shai Gilgeous-Alexander as the primary subject.**

---

## What This Answers

> *Does playing alongside a non-shooting big man measurably hurt a star point guard's ability to attack the rim?*

When a big man cannot stretch the floor (low 3-point attempt rate, high defensive rebound rate), opposing defenses can park in the paint — collapsing driving lanes and forcing the ball-handler into tougher mid-range looks or turnovers. This pipeline operationalizes that hypothesis: pull real NBA tracking data, classify lineup partners by spacing profile, and measure the difference in drive FG%, points-per-drive, and lineup win rate across groups.

---

## Architecture

```
┌─────────────┐    ┌──────────────────────────────────┐    ┌─────────────────┐
│   NBA API   │───▶│      Google Cloud Storage        │───▶│    BigQuery     │
│  nba_api    │    │  gs://bucket/player_stats/       │    │   nba_raw.*     │
│  library    │    │  gs://bucket/drive_stats/        │    │                 │
└─────────────┘    │  gs://bucket/lineups/            │    └───────┬─────────┘
                   └──────────────────────────────────┘            │
                                                                    ▼
                                                         ┌─────────────────┐
                                                         │   dbt Core      │
                                                         │ nba_staging.*   │
                                                         │ nba_marts.*     │
                                                         └───────┬─────────┘
                                                                 │
                   ┌──────────────────────────────────┐          ▼
                   │      Google Cloud Storage        │◀─┌─────────────────┐
                   │  gs://bucket/dashboard.html      │  │ Plotly Dashboard│
                   └──────────────────────────────────┘  │  (HTML export)  │
                                                         └─────────────────┘

Orchestration: Cloud Scheduler (daily 8am ET) ──▶ Cloud Run Job (Docker container)
```

---

## Tech Stack

| Layer | Technology | Purpose |
|---|---|---|
| Extract | Python 3.12 + `nba_api` | Pull player stats, drive tracking, and lineup data from NBA API |
| Load | Google Cloud Storage | Stage raw JSON before BigQuery ingestion |
| Warehouse | BigQuery | Columnar analytics warehouse; hosts raw, staging, and mart datasets |
| Transform | dbt Core | Two-layer SQL model DAG: staging (clean) + marts (business logic) |
| Serve | Plotly (HTML export) | Interactive 5-chart dashboard saved back to GCS |
| Containerize | Docker | Reproducible runtime for Cloud Run execution |
| Orchestrate | Cloud Run Jobs + Cloud Scheduler | Daily pipeline trigger at 8am ET (`0 13 * * *`) |
| Registry | Artifact Registry | Versioned Docker image storage |
| Auth | Application Default Credentials | Zero key files — ADC locally, attached SA identity in Cloud Run |

---

## Project Structure

```
nba-pipeline/
├── ingestion/
│   ├── extract_player_stats.py     # Season per-game stats for all players
│   ├── extract_drive_stats.py      # Drive tracking: FG%, pts/drive, drive freq
│   ├── extract_lineups.py          # 5-man lineup combinations + win/loss record
│   ├── extract_game_tracking.py    # Supplemental tracking data
│   ├── utils/                      # Shared GCS upload and BigQuery load helpers
│   └── run_all.py                  # Run all extracts sequentially
├── dbt/
│   ├── models/
│   │   ├── staging/
│   │   │   ├── stg_player_stats.sql
│   │   │   ├── stg_drive_stats.sql
│   │   │   └── stg_lineups.sql
│   │   └── marts/
│   │       ├── mart_big_classifications.sql   # Label each big: shooting vs non-shooting
│   │       ├── mart_star_pgs.sql              # Filter to PGs with >= 6 drives/game
│   │       ├── mart_lineup_big_tags.sql       # Join lineups to big classification
│   │       └── mart_pg_lineup_efficiency.sql  # Final aggregated analysis table
│   ├── macros/
│   │   └── generate_schema_name.sql           # Override dbt dataset naming convention
│   ├── dbt_project.yml
│   └── profiles.yml.example
├── dashboard.py                    # Plotly chart generation + GCS export
├── run_pipeline.py                 # Unified pipeline runner with CLI flags
├── Dockerfile                      # Cloud Run container definition
├── deploy.ps1                      # Initial GCP infrastructure deployment
├── refresh.ps1                     # Rebuild and redeploy Docker image
├── requirements.txt
└── PRD.md                          # Full product requirements and design decisions
```

---

## Data Model

### Staging Layer (`nba_staging`)

Thin cleaning models — enforce column types, rename to snake_case, filter nulls. No business logic.

| Model | Source | Output |
|---|---|---|
| `stg_player_stats` | `nba_raw.player_stats` | Typed per-game stats: pts, reb, ast, 3PA, DREB |
| `stg_drive_stats` | `nba_raw.drive_stats` | Drive frequency, drive FG%, drive points per attempt |
| `stg_lineups` | `nba_raw.lineups` | 5-man lineup combinations with win/loss record |

### Mart Layer (`nba_marts`)

Business logic layer. Each model builds on the previous.

| Model | Logic | Output |
|---|---|---|
| `mart_big_classifications` | `dreb_per_game >= 4.0 AND three_pa_per_game < 2.0` → non-shooting big | Every player labeled as shooting big, non-shooting big, or other |
| `mart_star_pgs` | `drives_per_game >= 6` threshold | Filtered set of star ball-handlers with full drive tracking metrics |
| `mart_lineup_big_tags` | Join lineups → big classifications | Each lineup tagged with its big man's spacing profile |
| `mart_pg_lineup_efficiency` | Aggregate by (PG, big_type) | Drive FG%, pts/drive, and win rate — split by big type per PG |

### Lineage

```
nba_raw.player_stats ──► stg_player_stats ──► mart_big_classifications ──┐
                                          └──► mart_star_pgs             │
                                                                          ▼
nba_raw.lineups      ──► stg_lineups      ──► mart_lineup_big_tags ──────► mart_pg_lineup_efficiency
                                                                          ▲
nba_raw.drive_stats  ──► stg_drive_stats  ──────────────────────────────┘
```

---

## Setup & Local Development

### Prerequisites

- Python 3.12+
- [Google Cloud SDK](https://cloud.google.com/sdk/docs/install) with `gcloud auth application-default login`
- dbt Core with BigQuery adapter (`dbt-bigquery`)
- Docker (for container builds only)

### Install

```bash
git clone <repo-url>
cd nba-pipeline
python -m venv venv
venv\Scripts\activate          # Windows
pip install -r requirements.txt
```

### Configure

Copy the dbt profiles example and fill in your GCP project ID and target dataset:

```bash
cp dbt/profiles.yml.example dbt/profiles.yml
```

Set environment variables (or populate a `.env` file):

```
GCP_PROJECT_ID=your-project-id
GCS_BUCKET_NAME=your-bucket-name
BQ_DATASET_RAW=nba_raw
```

Authenticate with GCP (no key file needed):

```bash
gcloud auth application-default login
```

### Run Locally

```bash
# Full pipeline: ingest → dbt → dashboard
python run_pipeline.py

# Run individual stages
python run_pipeline.py --ingest       # Extract + load to GCS/BigQuery only
python run_pipeline.py --dbt          # dbt run + test only
python run_pipeline.py --dashboard    # Regenerate dashboard HTML only
```

---

## Cloud Deployment

**First-time setup** — provisions GCS bucket, BigQuery datasets, Artifact Registry repo, Cloud Run Job, and Cloud Scheduler trigger:

```powershell
.\deploy.ps1
```

**Redeploy after code changes** — rebuilds the Docker image via Cloud Build and updates the Cloud Run Job:

```powershell
.\refresh.ps1
```

The Cloud Scheduler cron (`0 13 * * *`) triggers the Cloud Run Job daily at 8am ET. Execution logs are available in Cloud Logging under the job name.

---

## Key Design Decisions

- **Idempotent loads (`WRITE_TRUNCATE`):** Every BigQuery load job uses `WRITE_TRUNCATE`, so re-running the pipeline on the same day produces the same result — no duplicate rows, no manual cleanup required.

- **No service account key files:** Authentication uses Application Default Credentials (ADC) locally and the Cloud Run service account's attached identity in production. No JSON key files are committed or stored in the repo.

- **`generate_schema_name` dbt macro:** dbt's default behavior appends the project name to custom schema configs, producing datasets like `nba_staging_nba_marts`. A custom macro overrides this so models deploy to the exact dataset names specified in `dbt_project.yml` (`nba_staging`, `nba_marts`).

- **`create_bqstorage_client=False`:** The BigQuery Python client defaults to using the BigQuery Storage Read API for faster `to_dataframe()` downloads. Disabling it removes the need to enable and grant permissions for that additional API, reducing IAM surface area without meaningful performance impact at this data volume.

- **Non-shooting big classification threshold:** `dreb_per_game >= 4.0 AND three_pa_per_game < 2.0` is grounded in current NBA spacing norms. A player averaging fewer than 2 three-point attempts per game while posting 4+ defensive rebounds per game is operating as a traditional paint-anchored big — the archetype most likely to collapse driving lanes for a ball-dominant PG.

---

## Dashboard

Five interactive Plotly charts exported to `dashboard.html` and uploaded to GCS:

1. **Scatter** — spacing score vs drive FG% per lineup type
2. **Grouped bar** — lineup win% per star PG, split by big classification
3. **Diverging bar** — win% delta (shooting big minus non-shooting big) per PG
4. **Cross-player comparison** — drive metrics side-by-side across star PGs
5. **Radar chart** — drive efficiency profile for top PG + big-type groupings

---

## License

MIT
