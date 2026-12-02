
    
    

with all_values as (

    select
        acquisition_method as value_field,
        count(*) as n_records

    from "bcar"."analytics"."stg_source_snapshots"
    group by acquisition_method

)

select *
from all_values
where value_field not in (
    'api','csv'
)


