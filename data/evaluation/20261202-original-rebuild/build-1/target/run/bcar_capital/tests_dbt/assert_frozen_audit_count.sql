
    
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  

select 1 as failure
where (
    select count(*) from "bcar"."analytics"."fct_bank_capital_all_versions"
    where snapshot_id = '59b08d82774e6b72556c4a82131ce22d333d4683f818ae69b28dc2a0d0be2f1f' and dpa in ('1000', '1008')
) <> 90

  
  
      
    ) dbt_internal_test