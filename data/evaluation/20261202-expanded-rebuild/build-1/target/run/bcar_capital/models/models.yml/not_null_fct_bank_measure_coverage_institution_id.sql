
    
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  
    
    



select institution_id
from "bcar"."analytics"."fct_bank_measure_coverage"
where institution_id is null



  
  
      
    ) dbt_internal_test