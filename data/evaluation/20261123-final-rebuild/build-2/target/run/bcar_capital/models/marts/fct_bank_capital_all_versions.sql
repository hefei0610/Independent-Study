
    

    create  table
      "bcar"."analytics"."fct_bank_capital_all_versions__dbt_tmp"
  
    
    as (
      select
    snapshot_id,
    institution_id,
    fiscal_year,
    fiscal_quarter,
    dpa,
    institution_name,
    original_measure_label,
    raw_value,
    numeric_value as ratio_percent,
    value_status,
    acquisition_method,
    source_url,
    api_record_id,
    source_record_json
from "bcar"."analytics"."stg_bank_capital_observations"
    );
    
  