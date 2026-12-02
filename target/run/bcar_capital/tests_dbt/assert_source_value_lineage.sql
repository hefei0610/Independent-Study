
    
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  select modeled.*
from "bcar"."analytics"."fct_bank_capital_observations" as modeled
left join "bcar"."main"."raw_observations" as raw
    on modeled.snapshot_id = raw.snapshot_id
    and modeled.institution_id = raw.institution_id
    and modeled.fiscal_year = raw.fiscal_year
    and modeled.fiscal_quarter = raw.fiscal_quarter
    and modeled.dpa = raw.dpa
where raw.snapshot_id is null
   or modeled.raw_value is distinct from raw.raw_value
   or modeled.numeric_value is distinct from raw.numeric_value
   or modeled.original_measure_label is distinct from raw.measure_label
  
  
      
    ) dbt_internal_test