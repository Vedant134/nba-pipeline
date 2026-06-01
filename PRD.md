# Product Requirements Document
## NBA Driving Efficiency Pipeline

---

## 1. Problem Statement

Star point guards who attack the basket are among the most valuable players in the NBA. Their effectiveness depends heavily on floor spacing — if their teammates can't shoot from the perimeter, defenders collapse into the paint and eliminate driving lanes.

**Research Question:** Does having a non-shooting big man on the floor hurt SGA's (Shai Gilgeous-Alexander, OKC Thunder) driving efficiency — and if so, by how much?

This project answers that question with a production-grade data pipeline, not a spreadsheet.

---

## 2. Goal

Build an end-to-end ELT data pipeline that:

1. Extracts NBA tracking data from the public NBA API
2. Loads raw data into Google Cloud Storage and BigQuery
3. Transforms it using dbt into an analysis-ready mart table
4. Surfaces the answer in a Looker Studio dashboard

**Primary output:** A single table (`mart_pg_lineup_efficiency`) that compares SGA's drive efficiency metrics when playing with a shooting big vs. a non-shooting big.

---

## 3. Scope

### In Scope
- Season: 2024–25 NBA regular season
- Player focus: SGA (Shai Gilgeous-Alexander, OKC Thunder)
- Game tracking scope: all OKC games this season (~82 games)
- League-wide player stats (to classify all bigs)

### Out of Scope (MVP)
- Other teams or players beyond OKC (easily extensible)
- Playoff data
- Real-time / streaming ingestion
- Historical seasons
- Advanced lineup combinations (beyond most-used 5-man unit per game)

---

## 4. Success Metrics

The pipeline is successful when:

- [ ] All 4 raw tables load into BigQuery `nba_raw.*` without errors
- [ ] `dbt run` completes with 0 model failures
- [ ] `dbt test` passes all data quality tests
- [ ] `mart_pg_lineup_efficiency` contains at least 2 rows (one per `big_type`)
- [ ] `games_in_sample` per big_type is >= 10 (statistically meaningful)
- [ ] The Looker Studio dashboard shows a visible difference (or confirms none) between `shooting_big` and `non_shooting_big` rows

---

## 5. Tech Stack

| Layer | Tool | Why |
|---|---|---|
| Data Source | `nba_api` Python library | Free, no auth required, covers all NBA endpoints |
| Orchestration | Python (`run_all.py`) | Simple sequential runner, no Airflow overhead for MVP |
| Raw Storage | Google Cloud Storage (GCS) | Cheap, durable, native BigQuery integration |
| Warehouse | BigQuery | Serverless, SQL-native, free tier covers this project |
| Transformation | dbt Core | Version-controlled SQL, lineage graph, built-in testing |
| Visualization | Looker Studio | Free, native BigQuery connector |
| Environment | Python venv + `.env` | Secrets out of code, reproducible setup |
| Cloud Auth | GCP Service Account (JSON key) | Principle of least privilege |

---

## 6. Data Sources

### 6.1 LeagueDashPlayerStats
- **Endpoint:** `nba_api.stats.endpoints.LeagueDashPlayerStats`
- **Purpose:** Season-level stats for all players — used to classify bigs and identify star PGs
- **Key fields:** `PLAYER_ID`, `PLAYER_NAME`, `TEAM_ID`, `POS`, `GP`, `MIN`, `PTS`, `FG3A`
- **Raw table:** `nba_raw.player_stats`

### 6.2 PlayerDashPtDrive
- **Endpoint:** `nba_api.stats.endpoints.PlayerDashPtDrive`
- **Purpose:** Season-level drive stats for all players — SGA's baseline drive profile
- **Key fields:** `PLAYER_ID`, `DRIVES`, `DRIVE_FGA`, `DRIVE_FGM`, `DRIVE_FG_PCT`, `DRIVE_PTS`, `DRIVE_AST`, `DRIVE_TOV`
- **Raw table:** `nba_raw.drive_stats`

### 6.3 LeagueDashLineups
- **Endpoint:** `nba_api.stats.endpoints.LeagueDashLineups`
- **Purpose:** 5-man lineup stats — identify which bigs play with SGA
- **Key fields:** `GROUP_ID` (lineup identifier), `GROUP_NAME` (player names), `TEAM_ID`, `MIN`, `NET_RATING`
- **Raw table:** `nba_raw.lineups`

### 6.4 BoxScorePlayerTrackV2 (per game)
- **Endpoint:** `nba_api.stats.endpoints.BoxScorePlayerTrackV2`
- **Purpose:** Per-game player tracking including drives — the core SGA game-level data
- **Scope:** All OKC games (~82 API calls, rate-limited)
- **Key fields:** `PLAYER_ID`, `GAME_ID`, `TEAM_ID`, `DRIVES`, `DRIVE_FGA`, `DRIVE_FGM`, `DRIVE_FG_PCT`, `DRIVE_PTS`, `DRIVE_AST`, `DRIVE_TOV`
- **Raw table:** `nba_raw.game_tracking`

---

## 7. Data Model

### 7.1 Lineage

```
nba_raw.player_stats  ──► stg_player_stats ──► mart_big_classifications ──┐
                                           └──► mart_star_pgs             │
                                                                           ▼
nba_raw.lineups       ──► stg_lineups      ──► mart_lineup_big_tags ───────► mart_pg_lineup_efficiency
                                                                           ▲
nba_raw.game_tracking ──► stg_game_tracking ───────────────────────────────┘
nba_raw.drive_stats   ──► stg_drive_stats  ──► mart_star_pgs
```

### 7.2 Staging Layer (`nba_staging.*`)

Light transformation only — type casting, column renaming, null handling. No business logic.

| Model | Source Table | Purpose |
|---|---|---|
| `stg_player_stats` | `nba_raw.player_stats` | Clean season stats, typed columns |
| `stg_drive_stats` | `nba_raw.drive_stats` | Clean drive stats, typed columns |
| `stg_lineups` | `nba_raw.lineups` | Clean lineup data, typed columns |
| `stg_game_tracking` | `nba_raw.game_tracking` | Clean per-game tracking, typed columns |

### 7.3 Mart Layer (`nba_marts.*`)

Business logic lives here.

#### `mart_big_classifications`
Classifies every C/PF in the league:
- **Shooting big:** `three_pa_per_game >= 2.0` — credible 3-point threat, defenders must chase
- **Non-shooting big:** `three_pa_per_game < 2.0` — parks near basket, clogs driving lanes
- Includes `spacing_score` (0–1 normalized, capped at 5.0 3PA/game)
- Filter: `position IN ('C', 'PF', 'C-PF', 'PF-C', 'PF-SF')` AND `min_per_game >= 15`

#### `mart_star_pgs`
Identifies high-usage driving point guards:
- Filter: `drives_per_game >= 6`
- Includes season-level drive stats for context

#### `mart_lineup_big_tags`
Tags each 5-man lineup with whether a non-shooting big is present:
- Joins `stg_lineups` → `mart_big_classifications`
- Output: `big_type`, `has_non_shooting_big`, `big_player_name`, `big_spacing_score`

#### `mart_pg_lineup_efficiency` ← KEY OUTPUT TABLE
Core analysis table. For each star PG:
1. Pull per-game drive stats from `stg_game_tracking`
2. Identify each team's most-used 5-man lineup (by total season minutes, >= 20 min threshold)
3. Join PG game stats to that lineup's big classification
4. Aggregate by `(player_name, big_type)`

**Output columns:**

| Column | Description |
|---|---|
| `player_name` | Star PG name (e.g., Shai Gilgeous-Alexander) |
| `big_type` | `shooting_big` or `non_shooting_big` |
| `games_in_sample` | Number of games in this group |
| `avg_drives_per_game` | Drive frequency |
| `avg_drive_fg_pct` | Drive field goal percentage |
| `avg_drive_pts` | Points scored on drives |
| `avg_drive_ast` | Assists generated from drives |
| `avg_drive_tov` | Turnovers on drives |
| `avg_pts_per_drive_attempt` | Points per drive attempt |
| `drive_ast_rate_pct` | Assist rate on drives (%) |
| `drive_tov_rate_pct` | Turnover rate on drives (%) |

---

## 8. Key Business Logic Decisions

| Decision | Choice | Rationale |
|---|---|---|
| Non-shooting big threshold | < 2.0 3PA/game | Below 2 attempts, defenders don't need to guard the 3-point line |
| Big position filter | C, PF, C-PF, PF-C, PF-SF | Captures all traditional bigs regardless of dual-position listing |
| Min minutes filter for bigs | >= 15 min/game | Exclude garbage-time players who don't affect meaningful lineups |
| Primary lineup proxy | Most-used 5-man unit by total season minutes | Game-level lineup minutes not available in free API tier |
| Lineup minutes threshold | >= 20 total minutes as a unit | Filters out random lineups with no meaningful sample |
| Game tracking scope | OKC games only (MVP) | SGA plays for OKC; reduces API calls from ~1,200 to ~82 |
| Load strategy | `WRITE_TRUNCATE` | Idempotent — re-running the pipeline gives same result |

---

## 9. Infrastructure

### GCP Resources Required

| Resource | Name | Config |
|---|---|---|
| GCS Bucket | `nba-pipeline-raw` | Region: us-central1, Standard storage |
| BigQuery Dataset | `nba_raw` | Location: US |
| BigQuery Dataset | `nba_staging` | Location: US |
| BigQuery Dataset | `nba_marts` | Location: US |
| Service Account | `nba-pipeline-sa` | Roles: BigQuery Data Editor, BigQuery Job User, Storage Object Creator |

### Environment Variables

```
GCP_PROJECT_ID=<your-project-id>
GCS_BUCKET_NAME=nba-pipeline-raw
GOOGLE_APPLICATION_CREDENTIALS=<path-to-gcp-key.json>
```

---

## 10. Dashboard Specification

**Tool:** Looker Studio  
**Data source:** BigQuery → `nba_marts.mart_pg_lineup_efficiency`

**Charts:**

| Chart | X-axis | Y-axis | Purpose |
|---|---|---|---|
| Bar chart | `big_type` | `avg_drive_fg_pct` | Primary comparison — shooting efficiency |
| Bar chart | `big_type` | `avg_drives_per_game` | Drive frequency — does SGA drive less often? |
| Bar chart | `big_type` | `avg_pts_per_drive_attempt` | Points generated per drive |
| Bar chart | `big_type` | `drive_ast_rate_pct` | Passing out of drives |
| Bar chart | `big_type` | `drive_tov_rate_pct` | Turnover risk |
| Summary table | All columns | — | Full numbers for all PGs in sample |

**Filter:** Player name = "Shai Gilgeous-Alexander" (or show all star PGs)

---

## 11. Run Order

```bash
# 1. GCP setup (browser — one time)
#    Service account, bucket, datasets — see README.md §GCP Setup

# 2. Local setup
cd "c:\Users\vpanj\OneDrive\Documents\Claude\Pipeline cloud project\nba-pipeline"
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
pip install dbt-bigquery
copy .env.example .env
# Edit .env with your GCP_PROJECT_ID and GCS_BUCKET_NAME

# 3. Config edits — replace YOUR_GCP_PROJECT_ID in:
#    dbt/profiles.yml
#    dbt/models/staging/sources.yml

# 4. Ingest (5–15 min, ~82 API calls for game tracking)
python -m ingestion.run_all

# 5. Transform
cd dbt
dbt debug        # verify connection
dbt run          # build all models
dbt test         # run data quality tests

# 6. Dashboard
#    Looker Studio → New report → BigQuery → nba_marts.mart_pg_lineup_efficiency
```

---

## 12. Risks & Mitigations

| Risk | Mitigation |
|---|---|
| NBA API rate limits | `time.sleep(0.8)` between game tracking calls; graceful error handling per game |
| API endpoint deprecation | `nba_api` library abstracts endpoint versions |
| Small sample size (non-shooting big games) | `games_in_sample` column exposed in mart — flag if < 10 |
| Lineup proxy inaccuracy | Using most-used 5-man unit is a season-level proxy, not game-level — documented limitation |
| GCS bucket name collision | Add initials to bucket name if `nba-pipeline-raw` is taken |
