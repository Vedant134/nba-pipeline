-- Mart: tag every 5-man lineup with whether it contains a non-shooting big.
-- Logic: check all 5 player_id slots against mart_big_classifications.
-- If any of the 5 is classified as non_shooting_big → lineup is tagged accordingly.

with lineups as (
    select * from {{ ref('stg_lineups') }}
),

bigs as (
    select player_id, player_name, big_type, spacing_score
    from {{ ref('mart_big_classifications') }}
),

-- Join each player slot against big classifications
-- Only bigs will match (PGs/wings have no row in mart_big_classifications)
tagged as (
    select
        l.lineup_id,
        l.lineup_names,
        l.team_id,
        l.team_abbreviation,
        l.total_minutes,
        l.games_played,
        l.plus_minus,
        l.win_pct,
        l.player_id_1,
        l.player_id_2,
        l.player_id_3,
        l.player_id_4,
        l.player_id_5,

        -- Find the big in this lineup (first match across all 5 slots)
        coalesce(
            b1.player_name, b2.player_name, b3.player_name,
            b4.player_name, b5.player_name
        ) as big_player_name,

        coalesce(
            b1.big_type, b2.big_type, b3.big_type,
            b4.big_type, b5.big_type
        ) as big_type,

        coalesce(
            b1.spacing_score, b2.spacing_score, b3.spacing_score,
            b4.spacing_score, b5.spacing_score,
            0
        ) as big_spacing_score,

        case
            when coalesce(
                b1.big_type, b2.big_type, b3.big_type,
                b4.big_type, b5.big_type
            ) = 'non_shooting_big' then true
            else false
        end as has_non_shooting_big

    from lineups l
    left join bigs b1 on l.player_id_1 = b1.player_id
    left join bigs b2 on l.player_id_2 = b2.player_id
    left join bigs b3 on l.player_id_3 = b3.player_id
    left join bigs b4 on l.player_id_4 = b4.player_id
    left join bigs b5 on l.player_id_5 = b5.player_id
)

select * from tagged
