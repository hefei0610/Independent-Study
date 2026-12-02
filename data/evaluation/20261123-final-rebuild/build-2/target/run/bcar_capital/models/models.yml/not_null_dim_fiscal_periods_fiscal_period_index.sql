
    
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  
    
    



select fiscal_period_index
from "bcar"."analytics"."dim_fiscal_periods"
where fiscal_period_index is null



  
  
      
    ) dbt_internal_test