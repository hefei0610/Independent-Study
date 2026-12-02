
    
    

with all_values as (

    select
        coverage_status as value_field,
        count(*) as n_records

    from "bcar"."analytics"."fct_bank_measure_coverage"
    group by coverage_status

)

select *
from all_values
where value_field not in (
    'present_numeric','missing_observation','missing_or_invalid_value'
)


