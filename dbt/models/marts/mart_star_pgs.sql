-- Mart: identify star point guards by drive volume + join their season drive stats.
--
-- "Star PG" threshold: >= 6 drives per game (high-usage attackers).
-- SGA leads the league at ~20 drives/game — he qualifies easily.
-- Position not available from API — we rely on high drive volume as the PG signal.

with pg_stats as (
    select
        player_id,
        player_name,
        team_id,
        team_abbreviation,
        games_played,
        min_per_game
    from {{ ref('stg_player_stats') }}
    where min_per_game >= 25
),

pg_drives as (
    select
        player_id,
        drives_per_game,
        drive_fga_per_game,
        drive_fg_pct,
        drive_pts_per_game,
        drive_ast_per_game,
        drive_ast_rate,
        drive_tov_per_game,
        drive_tov_rate,
        pts_per_drive_attempt
    from {{ ref('stg_drive_stats') }}
    where drives_per_game >= 6
),

joined as (
    select
        s.player_id,
        s.player_name,
        s.team_id,
        s.team_abbreviation,
        s.games_played,
        s.min_per_game,
        d.drives_per_game,
        d.drive_fga_per_game,
        d.drive_fg_pct,
        d.drive_pts_per_game,
        d.drive_ast_per_game,
        d.drive_ast_rate,
        d.drive_tov_per_game,
        d.drive_tov_rate,
        d.pts_per_drive_attempt
    from pg_stats s
    inner join pg_drives d using (player_id)
)

select * from joined
-- To restrict MVP scope to SGA only, uncomment the line below:
-- where player_name like '%Gilgeous-Alexander%'
