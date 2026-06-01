"""
Extract player drive tracking stats from NBA API → GCS → BigQuery.
Core table: drives, drive FGA, drive FG%, drive PTS, drive AST, drive TOV per player per game.
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from dotenv import load_dotenv
load_dotenv()

from ingestion.utils.nba_api_helpers import fetch_drive_stats
from ingestion.utils.gcs_client import upload_df_to_gcs, load_gcs_to_bigquery


def run():
    df = fetch_drive_stats()
    print(f"Fetched drive stats for {len(df)} players")

    gcs_uri = upload_df_to_gcs(df, endpoint_name="drive_stats")
    load_gcs_to_bigquery(gcs_uri, table_id="drive_stats")
    print("extract_drive_stats complete.")


if __name__ == "__main__":
    run()
