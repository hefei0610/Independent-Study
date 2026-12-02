
    
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  select 1 as failure
where (select count(*) from "bcar"."analytics"."int_current_snapshot") <> 1
  
  
      
    ) dbt_internal_test