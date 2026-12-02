
    
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  
    
    



select fiscal_year
from "bcar"."analytics"."stg_bank_capital_observations"
where fiscal_year is null



  
  
      
    ) dbt_internal_test