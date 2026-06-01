-- Mart: classify every big man as a shooting big or non-shooting big.
--
-- Since position is not returned by LeagueDashPlayerStats in the current API,
-- we use defensive rebounding as a big proxy: dreb_per_game >= 4.0 captures
-- centers and power forwards while excluding guards and wings.
--
-- Shooting big threshold: >= 2.0 three-point attempts per game.
-- Non-shooting big: < 2.0 3PA/game — parks near the basket, clogs drive lanes.

with bigs as (
    select
        player_id,
        player_name,
        team_id,
        team_abbreviation,
        games_played,
        min_per_game,
        pts_per_game,
        three_pa_per_game,
        three_pm_per_game,
        three_p_pct,
        dreb_per_game
    from {{ ref('stg_player_stats') }}
    -- Use defensive rebounding as position proxy (bigs rebound, guards don't)
    where dreb_per_game >= 4.0
      and min_per_game >= 15
)

select
    player_id,
    player_name,
    team_id,
    team_abbreviation,
    games_played,
    min_per_game,
    pts_per_game,
    three_pa_per_game,
    three_pm_per_game,
    three_p_pct,
    dreb_per_game,

    case
        when three_pa_per_game >= 2.0 then 'shooting_big'
        else 'non_shooting_big'
    end as big_type,

    least(three_pa_per_game / 5.0, 1.0) as spacing_score

from bigs
