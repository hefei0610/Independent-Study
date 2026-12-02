
    
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  select 1 as failure
where (select count(*) from "bcar"."analytics"."dim_fiscal_periods") = 0
   or (select min(fiscal_period_index) from "bcar"."analytics"."dim_fiscal_periods") <> 2023 * 4
  
  
      
    ) dbt_internal_test