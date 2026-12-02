
    
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  
    
    



select snapshot_id
from "bcar"."analytics"."fct_bank_measure_coverage"
where snapshot_id is null



  
  
      
    ) dbt_internal_test