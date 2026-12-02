
    
    

with all_values as (

    select
        unit_symbol as value_field,
        count(*) as n_records

    from "bcar"."analytics"."dim_measures"
    group by unit_symbol

)

select *
from all_values
where value_field not in (
    '%','CAD thousands'
)


