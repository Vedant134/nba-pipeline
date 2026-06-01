-- Staging: clean drive tracking stats.
-- One row per player. Core metrics for measuring PG driving efficiency.

with source as (
    select * from {{ source('nba_raw', 'drive_stats') }}
),

renamed as (
    select
        cast(player_id as string)              as player_id,
        player_name,
        team_id,
        team_abbreviation,
        cast(gp as int64)                      as games_played,

        -- Volume
        cast(drives as float64)                as drives_per_game,
        cast(drive_fga as float64)             as drive_fga_per_game,

        -- Efficiency
        cast(drive_fg_pct as float64)          as drive_fg_pct,
        cast(drive_pts as float64)             as drive_pts_per_game,

        -- Creation / playmaking
        cast(drive_ast as float64)             as drive_ast_per_game,
        case
            when cast(drives as float64) > 0
            then cast(drive_ast as float64) / cast(drives as float64)
            else 0
        end                                    as drive_ast_rate,

        -- Turnover rate
        cast(drive_tov as float64)             as drive_tov_per_game,
        case
            when cast(drives as float64) > 0
            then cast(drive_tov as float64) / cast(drives as float64)
            else 0
        end                                    as drive_tov_rate,

        -- Points per drive attempt (composite efficiency)
        case
            when cast(drive_fga as float64) > 0
            then cast(drive_pts as float64) / cast(drive_fga as float64)
            else 0
        end                                    as pts_per_drive_attempt

    from source
    where player_name is not null
      and cast(gp as int64) >= 10
      and cast(drives as float64) > 0
)

select * from renamed
