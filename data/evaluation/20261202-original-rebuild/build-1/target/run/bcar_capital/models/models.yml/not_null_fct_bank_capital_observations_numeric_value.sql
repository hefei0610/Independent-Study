
    
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  
    
    



select numeric_value
from "bcar"."analytics"."fct_bank_capital_observations"
where numeric_value is null



  
  
      
    ) dbt_internal_test