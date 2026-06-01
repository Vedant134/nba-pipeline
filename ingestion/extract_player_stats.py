"""
Extract league-wide player stats from NBA API → GCS → BigQuery.
Used downstream to classify bigs (shooting vs non-shooting) and identify star PGs.
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from dotenv import load_dotenv
load_dotenv()

from ingestion.utils.nba_api_helpers import fetch_league_player_stats
from ingestion.utils.gcs_client import upload_df_to_gcs, load_gcs_to_bigquery


def run():
    df = fetch_league_player_stats()
    print(f"Fetched {len(df)} players")

    gcs_uri = upload_df_to_gcs(df, endpoint_name="player_stats")
    load_gcs_to_bigquery(gcs_uri, table_id="player_stats")
    print("extract_player_stats complete.")


if __name__ == "__main__":
    run()
