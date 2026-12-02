
    
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  
    
    

with child as (
    select from_snapshot_id as from_field
    from "bcar"."analytics"."fct_source_observation_revisions"
    where from_snapshot_id is not null
),

parent as (
    select snapshot_id as to_field
    from "bcar"."analytics"."stg_source_snapshots"
)

select
    from_field

from child
left join parent
    on child.from_field = parent.to_field

where parent.to_field is null



  
  
      
    ) dbt_internal_test