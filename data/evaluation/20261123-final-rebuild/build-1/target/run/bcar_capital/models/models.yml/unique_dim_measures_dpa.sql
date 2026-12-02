
    
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  
    
    

select
    dpa as unique_field,
    count(*) as n_records

from "bcar"."analytics"."dim_measures"
where dpa is not null
group by dpa
having count(*) > 1



  
  
      
    ) dbt_internal_test