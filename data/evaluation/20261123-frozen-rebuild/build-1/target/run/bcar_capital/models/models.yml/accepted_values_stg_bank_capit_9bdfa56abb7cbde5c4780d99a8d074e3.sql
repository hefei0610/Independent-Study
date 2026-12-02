
    
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  
    
    

with all_values as (

    select
        value_status as value_field,
        count(*) as n_records

    from "bcar"."analytics"."stg_bank_capital_observations"
    group by value_status

)

select *
from all_values
where value_field not in (
    'numeric','missing','invalid'
)



  
  
      
    ) dbt_internal_test