
  
  create view "missing_value"."analytics"."stg_scope_loads__dbt_tmp" as (
    select snapshot_id, scope_id, selected_observation_count, scope_json, applied_utc
from "missing_value"."main"."scope_loads"
  );
