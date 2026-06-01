-- THE KEY TABLE: PG drive efficiency split by big type.
--
-- For each star PG, we find their team's best lineup of EACH big type
-- (shooting_big and non_shooting_big), then join the PG's season stats
-- to both. This produces up to 2 rows per PG — one per big_type —
-- enabling direct before/after comparison.

with star_pgs as (
    select * from {{ ref('mart_star_pgs') }}
),

tagged as (
    select *
    from {{ ref('mart_lineup_big_tags') }}
    where total_minutes >= 20
      and big_type is not null
),

-- For each (team, big_type), pick the lineup with the most minutes.
-- This gives us the best representative lineup of each type per team.
best_per_type as (
    select
        *,
        row_number() over (
            partition by team_id, big_type
            order by total_minutes desc
        ) as type_rank
    from tagged
),

top_lineups as (
    select * from best_per_type where type_rank = 1
),

joined as (
    select
        sp.player_id,
        sp.player_name,
        sp.team_id,
        sp.team_abbreviation,
        sp.games_played,
        sp.min_per_game,
        sp.drives_per_game,
        sp.drive_fga_per_game,
        sp.drive_fg_pct,
        sp.drive_pts_per_game,
        sp.drive_ast_per_game,
        sp.drive_ast_rate,
        sp.drive_tov_per_game,
        sp.drive_tov_rate,
        sp.pts_per_drive_attempt,
        l.big_type,
        l.big_player_name,
        l.big_spacing_score,
        l.has_non_shooting_big,
        l.lineup_names  as primary_lineup,
        l.win_pct       as lineup_win_pct
    from star_pgs sp
    -- INNER join ensures both big_type rows exist for a PG to appear
    inner join top_lineups l on sp.team_id = l.team_id
)

select * from joined
order by player_name, big_type
