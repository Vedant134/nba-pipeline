import time
import os
import pandas as pd
from nba_api.stats.endpoints import (
    leaguedashplayerstats,
    leaguedashptstats,
    leaguedashlineups,
    boxscoreplayertrackv3,
)


SEASON = os.environ.get("SEASON", "2024-25")
SEASON_TYPE = os.environ.get("SEASON_TYPE", "Regular Season")
REQUEST_TIMEOUT = 30
SLEEP_BETWEEN_CALLS = 0.8  # seconds — avoids NBA API rate limiting


def _get_df(endpoint_obj) -> pd.DataFrame:
    """Extract first result set from any nba_api endpoint as a DataFrame."""
    time.sleep(SLEEP_BETWEEN_CALLS)
    return endpoint_obj.get_data_frames()[0]


def fetch_league_player_stats() -> pd.DataFrame:
    """All players: basic stats + 3PT metrics for big classification."""
    print(f"Fetching LeagueDashPlayerStats ({SEASON})...")
    endpoint = leaguedashplayerstats.LeagueDashPlayerStats(
        season=SEASON,
        season_type_all_star=SEASON_TYPE,
        per_mode_detailed="PerGame",
        timeout=REQUEST_TIMEOUT,
    )
    df = _get_df(endpoint)
    df.columns = [c.lower() for c in df.columns]
    return df


def fetch_drive_stats() -> pd.DataFrame:
    """Player-level drive tracking stats for all players."""
    print(f"Fetching LeagueDashPtStats (Drives, {SEASON})...")
    endpoint = leaguedashptstats.LeagueDashPtStats(
        season=SEASON,
        season_type_all_star=SEASON_TYPE,
        pt_measure_type="Drives",
        per_mode_simple="PerGame",
        player_or_team="Player",
        timeout=REQUEST_TIMEOUT,
    )
    df = _get_df(endpoint)
    df.columns = [c.lower() for c in df.columns]
    return df


def fetch_lineup_stats() -> pd.DataFrame:
    """All 5-man lineup combinations league-wide."""
    print(f"Fetching LeagueDashLineups ({SEASON})...")
    endpoint = leaguedashlineups.LeagueDashLineups(
        season=SEASON,
        season_type_all_star=SEASON_TYPE,
        measure_type_detailed_defense="Base",
        per_mode_detailed="Totals",
        group_quantity=5,
        timeout=REQUEST_TIMEOUT,
    )
    df = _get_df(endpoint)
    df.columns = [c.lower() for c in df.columns]
    return df


def fetch_game_tracking(game_id: str) -> pd.DataFrame:
    """Per-player tracking stats (including drives) for a single game."""
    time.sleep(SLEEP_BETWEEN_CALLS)
    endpoint = boxscoreplayertrackv3.BoxScorePlayerTrackV3(
        game_id=game_id,
        timeout=REQUEST_TIMEOUT,
    )
    df = _get_df(endpoint)
    df.columns = [c.lower() for c in df.columns]
    df["game_id"] = game_id
    return df
