
    
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  
    
    

select
    fiscal_period_index as unique_field,
    count(*) as n_records

from "bcar"."analytics"."dim_fiscal_periods"
where fiscal_period_index is not null
group by fiscal_period_index
having count(*) > 1



  
  
      
    ) dbt_internal_test