
    
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  select o.*
from "bcar"."analytics"."fct_bank_capital_observations" as o
left join "bcar"."analytics"."dim_fiscal_periods" as p
    on o.fiscal_year = p.fiscal_year and o.fiscal_quarter = p.fiscal_quarter
where p.fiscal_period_index is null
  
  
      
    ) dbt_internal_test