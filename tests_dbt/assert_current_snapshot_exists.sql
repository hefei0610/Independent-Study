select 1 as failure
where (select count(*) from {{ ref('int_current_snapshot') }}) <> 1
