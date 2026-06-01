"""
Extract per-game player tracking stats (including drives) for OKC games → GCS → BigQuery.
Scoped to OKC (SGA's team) for the MVP. Expand team_ids list to go league-wide.

Approach:
  1. Pull OKC game log to get all game IDs this season
  2. For each game, fetch BoxScorePlayerTrackV2 (drives per player per game)
  3. Concatenate all games → upload once to GCS → load to BigQuery
"""
import sys
import os
import time
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from dotenv import load_dotenv
load_dotenv()

import pandas as pd
from nba_api.stats.endpoints import teamgamelog
from nba_api.stats.static import teams

from ingestion.utils.nba_api_helpers import fetch_game_tracking, SEASON, SEASON_TYPE, REQUEST_TIMEOUT
from ingestion.utils.gcs_client import upload_df_to_gcs, load_gcs_to_bigquery


OKC_TEAM_NAME = "Oklahoma City Thunder"


def get_okc_team_id() -> int:
    okc = [t for t in teams.get_teams() if t["full_name"] == OKC_TEAM_NAME]
    if not okc:
        raise ValueError(f"Team not found: {OKC_TEAM_NAME}")
    return okc[0]["id"]


def get_okc_game_ids(team_id: int) -> list[str]:
    """Pull all OKC game IDs for the current season."""
    time.sleep(0.8)
    log = teamgamelog.TeamGameLog(
        team_id=team_id,
        season=SEASON,
        season_type_all_star=SEASON_TYPE,
        timeout=REQUEST_TIMEOUT,
    )
    df = log.get_data_frames()[0]
    game_ids = df["Game_ID"].tolist()
    print(f"Found {len(game_ids)} OKC games")
    return game_ids


def run():
    team_id = get_okc_team_id()
    game_ids = get_okc_game_ids(team_id)

    all_frames = []
    for i, game_id in enumerate(game_ids):
        print(f"  Fetching game {i+1}/{len(game_ids)}: {game_id}")
        try:
            df = fetch_game_tracking(game_id)
            all_frames.append(df)
        except Exception as e:
            print(f"  Warning: failed on game {game_id}: {e}")
            continue

    if not all_frames:
        raise RuntimeError("No game tracking data fetched.")

    combined = pd.concat(all_frames, ignore_index=True)
    print(f"Combined: {len(combined)} player-game rows across {len(all_frames)} games")

    gcs_uri = upload_df_to_gcs(combined, endpoint_name="game_tracking")
    load_gcs_to_bigquery(gcs_uri, table_id="game_tracking")
    print("extract_game_tracking complete.")


if __name__ == "__main__":
    run()
