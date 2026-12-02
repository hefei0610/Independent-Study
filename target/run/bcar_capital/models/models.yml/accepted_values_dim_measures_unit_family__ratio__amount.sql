
    
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  
    
    

with all_values as (

    select
        unit_family as value_field,
        count(*) as n_records

    from "bcar"."analytics"."dim_measures"
    group by unit_family

)

select *
from all_values
where value_field not in (
    'ratio','amount'
)



  
  
      
    ) dbt_internal_test