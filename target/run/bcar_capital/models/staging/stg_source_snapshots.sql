
  
  create view "missing_value"."analytics"."stg_source_snapshots__dbt_tmp" as (
    select
    snapshot_id,
    content_sha256,
    raw_sha256,
    source_url,
    acquisition_method,
    retrieved_utc,
    coalesce(
        try_strptime(retrieved_utc, '%Y%m%dT%H%M%SZ'),
        try_strptime(retrieved_utc, '%Y%m%dT%H%M%S%fZ'),
        try_cast(retrieved_utc as timestamp)
    ) as retrieved_at_utc,
    raw_path,
    source_row_count,
    selected_bank_row_count,
    selected_observation_count,
    manifest_json,
    loaded_utc
from "missing_value"."main"."source_snapshots"
  );
