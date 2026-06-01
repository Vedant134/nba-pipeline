-- Staging: clean and standardize raw player stats.
-- One row per player. Used for big classification and PG identification.
-- Note: position not returned by LeagueDashPlayerStats — big classification
-- uses defensive rebounding rate as a proxy instead.

with source as (
    select * from {{ source('nba_raw', 'player_stats') }}
),

renamed as (
    select
        cast(player_id as string)          as player_id,
        player_name,
        team_id,
        team_abbreviation,
        cast(gp as int64)                  as games_played,

        -- Scoring
        cast(pts as float64)               as pts_per_game,
        cast(fga as float64)               as fga_per_game,
        cast(fg_pct as float64)            as fg_pct,

        -- Three point metrics (key for big classification)
        cast(fg3a as float64)              as three_pa_per_game,
        cast(fg3m as float64)              as three_pm_per_game,
        case
            when cast(fg3a as float64) > 0
            then cast(fg3m as float64) / cast(fg3a as float64)
            else 0
        end                                as three_p_pct,

        -- Rebounding (proxy for identifying bigs — high dreb = big)
        cast(dreb as float64)              as dreb_per_game,
        cast(reb as float64)               as reb_per_game,

        -- Court time
        cast(min as float64)               as min_per_game

    from source
    where player_name is not null
      and cast(gp as int64) >= 10
)

select * from renamed
