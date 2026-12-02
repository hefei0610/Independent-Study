
    
    

with child as (
    select dpa as from_field
    from "bcar"."analytics"."fct_bank_capital_observations"
    where dpa is not null
),

parent as (
    select dpa as to_field
    from "bcar"."analytics"."dim_measures"
)

select
    from_field

from child
left join parent
    on child.from_field = parent.to_field

where parent.to_field is null


