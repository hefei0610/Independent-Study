
    
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  
    
    



select value_status
from "bcar"."analytics"."stg_bank_capital_observations"
where value_status is null



  
  
      
    ) dbt_internal_test