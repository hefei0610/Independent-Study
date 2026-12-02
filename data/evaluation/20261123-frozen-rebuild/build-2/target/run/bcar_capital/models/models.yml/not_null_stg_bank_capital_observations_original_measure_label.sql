
    
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  
    
    



select original_measure_label
from "bcar"."analytics"."stg_bank_capital_observations"
where original_measure_label is null



  
  
      
    ) dbt_internal_test