
    

    create  table
      "missing_value"."analytics"."fct_source_observation_revisions__dbt_tmp"
  
    
    as (
      with revision_items as (
    select d.from_snapshot_id, d.to_snapshot_id, 'added' as change_type, item.value as detail
    from "missing_value"."analytics"."stg_snapshot_diffs" as d,
         json_each(d.details_json, '$.added') as item
    union all
    select d.from_snapshot_id, d.to_snapshot_id, 'removed' as change_type, item.value as detail
    from "missing_value"."analytics"."stg_snapshot_diffs" as d,
         json_each(d.details_json, '$.removed') as item
    union all
    select d.from_snapshot_id, d.to_snapshot_id, 'changed' as change_type, item.value as detail
    from "missing_value"."analytics"."stg_snapshot_diffs" as d,
         json_each(d.details_json, '$.changed') as item
)
select
    from_snapshot_id,
    to_snapshot_id,
    change_type,
    json_extract_string(detail, '$.key[0]') as institution_id,
    json_extract_string(detail, '$.key[1]') as fiscal_year,
    json_extract_string(detail, '$.key[2]') as fiscal_quarter,
    json_extract_string(detail, '$.key[3]') as dpa,
    json_extract_string(detail, '$.old[0]') as old_measure_label,
    json_extract_string(detail, '$.old[1]') as old_raw_value,
    json_extract_string(detail, '$.old[2]') as old_value_status,
    json_extract_string(detail, '$.new[0]') as new_measure_label,
    json_extract_string(detail, '$.new[1]') as new_raw_value,
    json_extract_string(detail, '$.new[2]') as new_value_status
from revision_items
    );
    
  