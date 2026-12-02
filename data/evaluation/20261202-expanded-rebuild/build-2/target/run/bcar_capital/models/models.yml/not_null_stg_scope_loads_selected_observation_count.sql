
    
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  
    
    



select selected_observation_count
from "bcar"."analytics"."stg_scope_loads"
where selected_observation_count is null



  
  
      
    ) dbt_internal_test