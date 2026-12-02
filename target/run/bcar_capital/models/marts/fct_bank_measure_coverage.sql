
    

    create  table
      "missing_value"."analytics"."fct_bank_measure_coverage__dbt_tmp"
  
    
    as (
      select
    current_snapshot.snapshot_id,
    banks.institution_id,
    measures.dpa,
    periods.fiscal_year,
    periods.fiscal_quarter,
    case
        when observations.snapshot_id is null then 'missing_observation'
        when observations.value_status <> 'numeric' or observations.numeric_value is null
            then 'missing_or_invalid_value'
        else 'present_numeric'
    end as coverage_status,
    case when observations.snapshot_id is null then 0 else 1 end as observation_count
from "missing_value"."analytics"."int_current_snapshot" as current_snapshot
cross join "missing_value"."analytics"."dim_institutions" as banks
cross join "missing_value"."analytics"."dim_measures" as measures
cross join "missing_value"."analytics"."dim_fiscal_periods" as periods
left join "missing_value"."analytics"."fct_bank_capital_observations" as observations
    on observations.snapshot_id = current_snapshot.snapshot_id
    and observations.institution_id = banks.institution_id
    and observations.dpa = measures.dpa
    and observations.fiscal_year = periods.fiscal_year
    and observations.fiscal_quarter = periods.fiscal_quarter
where periods.fiscal_period_index >= measures.start_period_index
    );
    
  