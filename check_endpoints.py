from nba_api.stats.endpoints import leaguedashptstats
import time
time.sleep(1)
df = leaguedashptstats.LeagueDashPtStats(
    season='2024-25',
    pt_measure_type='Drives',
    per_mode_simple='PerGame',
    player_or_team='Player'
).get_data_frames()[0]
print(list(df.columns))
print(df[df['PLAYER_NAME'].str.contains('Gilgeous', na=False)][['PLAYER_ID','PLAYER_NAME','DRIVES','DRIVE_FGA','DRIVE_FG_PCT','DRIVE_PTS','DRIVE_AST','DRIVE_TOV']].to_string())
