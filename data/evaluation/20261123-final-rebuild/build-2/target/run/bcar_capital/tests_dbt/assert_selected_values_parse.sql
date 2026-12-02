
    
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  select *
from "bcar"."analytics"."fct_bank_capital_observations"
where value_status <> 'numeric'
   or raw_value is null
   or ratio_percent is null
   or try_cast(raw_value as decimal(20, 6)) is distinct from ratio_percent
  
  
      
    ) dbt_internal_test