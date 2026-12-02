
    
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  
    
    



select source_url
from "bcar"."analytics"."stg_source_snapshots"
where source_url is null



  
  
      
    ) dbt_internal_test