
    

    create  table
      "bcar"."analytics"."fct_source_version_changes__dbt_tmp"
  
    
    as (
      select
    d.from_snapshot_id,
    d.to_snapshot_id,
    old_source.retrieved_utc as from_retrieved_utc,
    new_source.retrieved_utc as to_retrieved_utc,
    d.added_count,
    d.removed_count,
    d.changed_count,
    d.details_json
from "bcar"."analytics"."stg_snapshot_diffs" as d
join "bcar"."analytics"."stg_source_snapshots" as old_source
    on d.from_snapshot_id = old_source.snapshot_id
join "bcar"."analytics"."stg_source_snapshots" as new_source
    on d.to_snapshot_id = new_source.snapshot_id
    );
    
  