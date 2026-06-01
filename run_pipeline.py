"""
Master pipeline runner. One command runs everything end-to-end:
  python run_pipeline.py            -- ingest + transform + dashboard
  python run_pipeline.py --ingest   -- ingestion only
  python run_pipeline.py --dbt      -- dbt run + test only
  python run_pipeline.py --dashboard -- dashboard only
  python run_pipeline.py --docs     -- generate + serve dbt docs (lineage graph)

When running inside Cloud Run (CLOUD_RUN_JOB env var is set automatically),
the dashboard step saves HTML to GCS instead of opening a browser.
"""
import sys
import os
import subprocess
import argparse
import time
from pathlib import Path

# ── paths ────────────────────────────────────────────────────────────────────
ROOT = Path(__file__).parent
DBT_DIR = ROOT / "dbt"

# Cloud Run sets this env var automatically — used to skip browser-open
IS_CLOUD = bool(os.environ.get("CLOUD_RUN_JOB") or os.environ.get("K_SERVICE"))

# ── env ───────────────────────────────────────────────────────────────────────
from dotenv import load_dotenv
load_dotenv(ROOT / ".env")

sys.path.insert(0, str(ROOT))
from ingestion.utils.env_check import validate


def _header(msg: str):
    print(f"\n{'=' * 55}")
    print(f"  {msg}")
    print(f"{'=' * 55}")


def run_ingestion():
    _header("STEP 1 / 3 — Ingestion (NBA API → GCS → BigQuery)")
    from ingestion.extract_player_stats import run as run_player_stats
    from ingestion.extract_drive_stats import run as run_drive_stats
    from ingestion.extract_lineups import run as run_lineups

    run_player_stats()
    run_drive_stats()
    run_lineups()
    print("\n[ingestion] Complete — nba_raw.* tables loaded.")


def run_dbt():
    _header("STEP 2 / 3 — dbt (transform + test)")

    # Run dbt from inside the dbt/ subdirectory so it finds dbt_project.yml
    def dbt(cmd: list[str]) -> int:
        result = subprocess.run(
            ["dbt"] + cmd,
            cwd=str(DBT_DIR),
            capture_output=False,
        )
        return result.returncode

    print("[dbt] Running models...")
    if dbt(["run"]) != 0:
        print("[dbt] ERROR: dbt run failed. Check logs/dbt.log inside the dbt/ folder.")
        sys.exit(1)

    print("\n[dbt] Running tests...")
    if dbt(["test"]) != 0:
        print("[dbt] WARNING: One or more dbt tests failed. Review above output.")
        # Tests failing is a warning, not a pipeline halt for MVP

    print("\n[dbt] Complete — nba_staging.* and nba_marts.* tables built.")


def run_dashboard():
    _header("STEP 3 / 3 — Dashboard")
    try:
        import importlib.util
        spec = importlib.util.spec_from_file_location("dashboard", ROOT / "dashboard.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        if IS_CLOUD:
            # In Cloud Run: build HTML and upload to GCS, no browser
            from google.cloud import storage
            df = mod.fetch_data()
            html = mod.build_dashboard(df)
            bucket_name = os.environ["GCS_BUCKET_NAME"]
            blob_path = "dashboard/index.html"
            client = storage.Client()
            client.bucket(bucket_name).blob(blob_path).upload_from_string(
                html, content_type="text/html"
            )
            print(f"[dashboard] Saved to gs://{bucket_name}/{blob_path}")
        else:
            mod.main()
    except Exception as e:
        print(f"[dashboard] WARNING: {e}")
        print(f"[dashboard] Run manually: python dashboard.py")


def run_docs():
    _header("dbt Docs — Lineage Graph")

    def dbt(cmd: list[str]) -> int:
        result = subprocess.run(
            ["dbt"] + cmd,
            cwd=str(DBT_DIR),
            capture_output=False,
        )
        return result.returncode

    print("[dbt] Generating docs catalog...")
    if dbt(["docs", "generate"]) != 0:
        print("[dbt] ERROR: dbt docs generate failed. Check logs above.")
        sys.exit(1)

    print("\nOpen http://localhost:8081 in your browser to view the lineage graph")
    print("(Press Ctrl+C to stop the server)\n")
    dbt(["docs", "serve", "--port", "8081"])


def main():
    parser = argparse.ArgumentParser(description="NBA Pipeline runner")
    parser.add_argument("--ingest", action="store_true", help="Ingestion only")
    parser.add_argument("--dbt", action="store_true", help="dbt run + test only")
    parser.add_argument("--dashboard", action="store_true", help="Dashboard only")
    parser.add_argument("--docs", action="store_true",
                        help="Generate and serve dbt docs (lineage graph) at http://localhost:8081")
    args = parser.parse_args()

    # --docs is a standalone mode — does not run the pipeline
    if args.docs:
        run_docs()
        return

    validate()

    run_all = not any([args.ingest, args.dbt, args.dashboard])

    if args.ingest or run_all:
        run_ingestion()

    if args.dbt or run_all:
        run_dbt()

    if args.dashboard or run_all:
        if IS_CLOUD:
            time.sleep(10)  # brief wait for BigQuery table metadata to propagate after dbt
        run_dashboard()

    _header("Pipeline complete.")


if __name__ == "__main__":
    start = time.time()
    main()
    elapsed = time.time() - start
    print(f"\nTotal runtime: {elapsed:.0f}s")
