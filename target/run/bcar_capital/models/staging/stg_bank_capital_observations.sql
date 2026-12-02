
  
  create view "missing_value"."analytics"."stg_bank_capital_observations__dbt_tmp" as (
    select
    o.snapshot_id,
    o.institution_id,
    o.institution_name,
    o.industry_group,
    o.fiscal_year,
    o.fiscal_quarter,
    o.dpa,
    o.measure_label as original_measure_label,
    o.raw_value,
    o.numeric_value,
    o.value_status,
    o.return_code,
    o.api_record_id,
    o.source_record_json,
    s.acquisition_method,
    s.source_url,
    s.retrieved_utc,
    s.raw_sha256
from "missing_value"."main"."raw_observations" as o
join "missing_value"."analytics"."stg_source_snapshots" as s
    on o.snapshot_id = s.snapshot_id
  );
