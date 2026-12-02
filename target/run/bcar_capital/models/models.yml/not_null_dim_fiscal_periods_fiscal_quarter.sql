
    
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  
    
    



select fiscal_quarter
from "bcar"."analytics"."dim_fiscal_periods"
where fiscal_quarter is null



  
  
      
    ) dbt_internal_test