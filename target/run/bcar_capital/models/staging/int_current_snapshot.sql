
  
  create view "missing_value"."analytics"."int_current_snapshot__dbt_tmp" as (
    select
    snapshot_id,
    source_url,
    acquisition_method,
    retrieved_at_utc,
    loaded_utc
from "missing_value"."analytics"."stg_source_snapshots"
qualify row_number() over (
    order by retrieved_at_utc desc nulls last, loaded_utc desc, snapshot_id desc
) = 1
  );
