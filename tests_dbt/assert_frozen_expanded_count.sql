{% set frozen_id = var('expanded_snapshot_id', none) %}
{% if frozen_id is not none %}
select 1 as failure
where (
    select count(*) from {{ ref('fct_bank_capital_all_versions') }}
    where snapshot_id = '{{ frozen_id }}'
) <> 309
{% else %}
select 1 as failure where false
{% endif %}
