
    
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  
    
    



select from_snapshot_id
from "bcar"."analytics"."stg_snapshot_diffs"
where from_snapshot_id is null



  
  
      
    ) dbt_internal_test