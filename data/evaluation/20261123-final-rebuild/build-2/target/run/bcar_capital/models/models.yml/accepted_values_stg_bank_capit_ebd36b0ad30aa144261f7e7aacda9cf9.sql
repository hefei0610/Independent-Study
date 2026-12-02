
    
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  
    
    

with all_values as (

    select
        institution_id as value_field,
        count(*) as n_records

    from "bcar"."analytics"."stg_bank_capital_observations"
    group by institution_id

)

select *
from all_values
where value_field not in (
    '27997','27999','28002'
)



  
  
      
    ) dbt_internal_test