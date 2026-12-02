
    
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  
    
    



select source_record_json
from "bcar"."analytics"."fct_bank_capital_observations"
where source_record_json is null



  
  
      
    ) dbt_internal_test