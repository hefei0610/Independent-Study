
    
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  select institution_id, fiscal_year, fiscal_quarter, dpa
from "bcar"."analytics"."fct_bank_capital_observations"
group by all
having count(*) <> 1
  
  
      
    ) dbt_internal_test