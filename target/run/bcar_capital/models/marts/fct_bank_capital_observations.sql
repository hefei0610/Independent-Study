
    

    create  table
      "missing_value"."analytics"."fct_bank_capital_observations__dbt_tmp"
  
    
    as (
      select
    o.snapshot_id,
    o.institution_id,
    o.fiscal_year,
    o.fiscal_quarter,
    o.dpa,
    o.institution_name,
    o.original_measure_label,
    o.raw_value,
    o.numeric_value,
    case when m.unit_family = 'ratio' then o.numeric_value else null end as ratio_percent,
    o.value_status,
    o.acquisition_method,
    o.source_url,
    o.api_record_id,
    o.source_record_json
from "missing_value"."analytics"."stg_bank_capital_observations" as o
join "missing_value"."analytics"."int_current_snapshot" as current_snapshot
    on o.snapshot_id = current_snapshot.snapshot_id
join "missing_value"."analytics"."dim_measures" as m on o.dpa = m.dpa
    );
    
  