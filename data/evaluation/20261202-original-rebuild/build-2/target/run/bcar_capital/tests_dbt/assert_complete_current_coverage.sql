
    
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  select *
from "bcar"."analytics"."fct_bank_measure_coverage"
where coverage_status <> 'present_numeric' or observation_count <> 1
  
  
      
    ) dbt_internal_test