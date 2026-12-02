
    
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  with actual as (
    select
        from_snapshot_id,
        to_snapshot_id,
        count(*) filter (where change_type = 'added') as added_count,
        count(*) filter (where change_type = 'removed') as removed_count,
        count(*) filter (where change_type = 'changed') as changed_count
    from "bcar"."analytics"."fct_source_observation_revisions"
    group by 1, 2
)
select summary.*
from "bcar"."analytics"."fct_source_version_changes" as summary
left join actual
    on summary.from_snapshot_id = actual.from_snapshot_id
    and summary.to_snapshot_id = actual.to_snapshot_id
where summary.added_count <> coalesce(actual.added_count, 0)
   or summary.removed_count <> coalesce(actual.removed_count, 0)
   or summary.changed_count <> coalesce(actual.changed_count, 0)
  
  
      
    ) dbt_internal_test