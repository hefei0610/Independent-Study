
    
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  select o.*
from "bcar"."analytics"."fct_bank_capital_observations" as o
cross join "bcar"."analytics"."int_current_snapshot" as current_snapshot
where o.snapshot_id <> current_snapshot.snapshot_id
  
  
      
    ) dbt_internal_test