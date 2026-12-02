
    
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  
    
    



select measure_label
from "bcar"."analytics"."dim_measures"
where measure_label is null



  
  
      
    ) dbt_internal_test