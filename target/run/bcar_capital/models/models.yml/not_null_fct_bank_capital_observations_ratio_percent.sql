
    
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  
    
    



select ratio_percent
from "revision_test"."analytics"."fct_bank_capital_observations"
where ratio_percent is null



  
  
      
    ) dbt_internal_test