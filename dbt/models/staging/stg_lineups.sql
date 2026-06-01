-- Staging: clean 5-man lineup combinations.
-- One row per lineup. Parses player IDs out of group_id for big-tagging in marts.
-- group_id format from NBA API: "1628983 - 203500 - 1629029 - 203999 - 203954"

with source as (
    select * from {{ source('nba_raw', 'lineups') }}
),

renamed as (
    select
        -- Lineup identity
        group_id                                            as lineup_id,
        group_name                                          as lineup_names,
        team_id,
        team_abbreviation,

        -- Parse the 5 player IDs out of group_id (format: "-id1-id2-id3-id4-id5-")
        -- Split on '-', skip index 0 (empty string before leading dash)
        trim(split(group_id, '-')[safe_offset(1)])          as player_id_1,
        trim(split(group_id, '-')[safe_offset(2)])          as player_id_2,
        trim(split(group_id, '-')[safe_offset(3)])          as player_id_3,
        trim(split(group_id, '-')[safe_offset(4)])          as player_id_4,
        trim(split(group_id, '-')[safe_offset(5)])          as player_id_5,

        -- Usage
        cast(min as float64)                                as total_minutes,
        cast(gp as int64)                                   as games_played,
        cast(plus_minus as float64)                         as plus_minus,

        -- Net rating derived from win %
        cast(w_pct as float64)                              as win_pct,
        cast(w as int64)                                    as wins,
        cast(l as int64)                                    as losses,

        -- Scoring efficiency
        cast(pts as float64)                                as pts,
        cast(fg_pct as float64)                             as fg_pct,
        cast(fg3_pct as float64)                            as fg3_pct

    from source
    where group_id is not null
)

select * from renamed
