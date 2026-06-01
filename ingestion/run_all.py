"""
Master ingestion runner. Runs all 4 extraction scripts in order.
Run this after GCP setup is complete.

Usage:
    python -m ingestion.run_all
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from dotenv import load_dotenv
load_dotenv()

from ingestion.extract_player_stats import run as run_player_stats
from ingestion.extract_drive_stats import run as run_drive_stats
from ingestion.extract_lineups import run as run_lineups


if __name__ == "__main__":
    print("=" * 50)
    print("Step 1/3: Player Stats")
    print("=" * 50)
    run_player_stats()

    print("\n" + "=" * 50)
    print("Step 2/3: Drive Stats")
    print("=" * 50)
    run_drive_stats()

    print("\n" + "=" * 50)
    print("Step 3/3: Lineup Stats")
    print("=" * 50)
    run_lineups()

    print("\nAll ingestion complete. Raw tables loaded into BigQuery nba_raw.*")
