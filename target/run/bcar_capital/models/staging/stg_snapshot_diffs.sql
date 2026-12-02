
  
  create view "missing_value"."analytics"."stg_snapshot_diffs__dbt_tmp" as (
    select
    from_snapshot_id,
    to_snapshot_id,
    added_count,
    removed_count,
    changed_count,
    details_json
from "missing_value"."main"."snapshot_diffs"
  );
