
    
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  select o.*
from "bcar"."analytics"."fct_bank_capital_observations" as o
join "bcar"."analytics"."dim_measures" as m on o.dpa = m.dpa
where cast(o.fiscal_year as integer) * 4
    + cast(regexp_extract(o.fiscal_quarter, '^Q([1-4]) - ', 1) as integer) - 1
    < m.start_period_index
  
  
      
    ) dbt_internal_test