-- Override dbt's default schema naming so models land in the schema declared
-- in dbt_project.yml exactly — not "{target_dataset}_{custom_schema}".
-- Without this macro, staging models go to nba_staging_nba_staging and
-- mart models go to nba_staging_nba_marts. With it: nba_staging and nba_marts.

{% macro generate_schema_name(custom_schema_name, node) -%}
    {%- if custom_schema_name is none -%}
        {{ target.schema }}
    {%- else -%}
        {{ custom_schema_name | trim }}
    {%- endif -%}
{%- endmacro %}
