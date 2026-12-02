
    
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  
    
    

with all_values as (

    select
        unit_symbol as value_field,
        count(*) as n_records

    from "revision_test"."analytics"."dim_measures"
    group by unit_symbol

)

select *
from all_values
where value_field not in (
    '%'
)



  
  
      
    ) dbt_internal_test