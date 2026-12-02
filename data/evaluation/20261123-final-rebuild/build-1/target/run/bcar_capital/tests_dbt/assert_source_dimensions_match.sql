
    
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  select o.*
from "bcar"."analytics"."fct_bank_capital_observations" as o
join "bcar"."analytics"."dim_institutions" as i on o.institution_id = i.institution_id
join "bcar"."analytics"."dim_measures" as m on o.dpa = m.dpa
where o.institution_name is distinct from i.institution_name
   or o.original_measure_label is distinct from m.measure_label
  
  
      
    ) dbt_internal_test