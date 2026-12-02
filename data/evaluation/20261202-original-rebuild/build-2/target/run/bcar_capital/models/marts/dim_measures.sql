
    

    create  table
      "bcar"."analytics"."dim_measures__dbt_tmp"
  
    
    as (
      select
    cast(dpa as varchar) as dpa,
    cast(measure_code as varchar) as measure_code,
    cast(measure_label as varchar) as measure_label,
    cast(display_name as varchar) as display_name,
    cast(unit_symbol as varchar) as unit_symbol,
    cast(unit_family as varchar) as unit_family,
    cast(start_year as integer) as start_year,
    cast(start_quarter as integer) as start_quarter,
    cast(start_year as integer) * 4 + cast(start_quarter as integer) - 1 as start_period_index,
    cast(comparability_note as varchar) as comparability_note
from read_json_auto('config/metrics.json')

where dpa in ('1000', '1008')

    );
    
  