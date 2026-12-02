
    
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  
    
    



select acquisition_method
from "bcar"."analytics"."stg_source_snapshots"
where acquisition_method is null



  
  
      
    ) dbt_internal_test