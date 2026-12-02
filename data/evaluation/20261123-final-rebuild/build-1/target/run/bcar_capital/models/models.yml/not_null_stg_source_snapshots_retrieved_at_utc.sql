
    
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  
    
    



select retrieved_at_utc
from "bcar"."analytics"."stg_source_snapshots"
where retrieved_at_utc is null



  
  
      
    ) dbt_internal_test