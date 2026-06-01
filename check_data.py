import os
from dotenv import load_dotenv
from google.cloud import bigquery

load_dotenv()
PROJECT_ID = os.environ["GCP_PROJECT_ID"]
client = bigquery.Client(project=PROJECT_ID)

# Resolve the correct dataset name (pre-macro vs post-macro)
for dataset in ["nba_marts", "nba_staging_nba_marts"]:
    try:
        df = client.query(f"""
            SELECT player_name, team_abbreviation, big_type, big_player_name,
                   drives_per_game, drive_fg_pct, drive_pts_per_game, pts_per_drive_attempt
            FROM `{PROJECT_ID}.{dataset}.mart_pg_lineup_efficiency`
            ORDER BY drives_per_game DESC
        """).to_dataframe(create_bqstorage_client=False)
        print(f"=== mart_pg_lineup_efficiency ({dataset}) ===")
        print(f"Total rows: {len(df)}")
        print(df.to_string())

        print("\n=== big_type breakdown ===")
        print(df.groupby("big_type").agg(
            count=("player_name", "count"),
            avg_drive_fg_pct=("drive_fg_pct", "mean"),
            avg_drives_per_game=("drives_per_game", "mean"),
            avg_pts_per_drive=("pts_per_drive_attempt", "mean")
        ).round(3).to_string())
        break
    except Exception as e:
        print(f"[skip] {dataset}: {e}")
