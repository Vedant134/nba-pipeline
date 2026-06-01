"""
Extract 5-man lineup combinations from NBA API → GCS → BigQuery.
Used to identify which lineups contain non-shooting bigs alongside star PGs.

Note: The API returns player names as a '+'-delimited string in group_set field
and player IDs as individual player_id_1 through player_id_5 columns.
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from dotenv import load_dotenv
load_dotenv()

from ingestion.utils.nba_api_helpers import fetch_lineup_stats
from ingestion.utils.gcs_client import upload_df_to_gcs, load_gcs_to_bigquery


def run():
    df = fetch_lineup_stats()

    # Filter to lineups with meaningful minutes (noise reduction)
    df = df[df["min"] >= 10].reset_index(drop=True)
    print(f"Fetched {len(df)} lineup combinations (>= 10 min)")

    gcs_uri = upload_df_to_gcs(df, endpoint_name="lineups")
    load_gcs_to_bigquery(gcs_uri, table_id="lineups")
    print("extract_lineups complete.")


if __name__ == "__main__":
    run()
