
    
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  
    
    



select unit_family
from "bcar"."analytics"."dim_measures"
where unit_family is null



  
  
      
    ) dbt_internal_test