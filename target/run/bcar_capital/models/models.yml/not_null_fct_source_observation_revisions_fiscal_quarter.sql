
    
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  
    
    



select fiscal_quarter
from "bcar"."analytics"."fct_source_observation_revisions"
where fiscal_quarter is null



  
  
      
    ) dbt_internal_test