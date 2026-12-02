
    
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  
    
    



select start_period_index
from "bcar"."analytics"."dim_measures"
where start_period_index is null



  
  
      
    ) dbt_internal_test