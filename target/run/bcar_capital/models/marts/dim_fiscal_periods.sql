
    

    create  table
      "missing_value"."analytics"."dim_fiscal_periods__dbt_tmp"
  
    
    as (
      with observed as (
    select
        cast(o.fiscal_year as integer) * 4
            + cast(regexp_extract(o.fiscal_quarter, '^Q([1-4]) - ', 1) as integer) - 1
            as period_index
    from "missing_value"."analytics"."stg_bank_capital_observations" as o
    join "missing_value"."analytics"."int_current_snapshot" as current_snapshot
        on o.snapshot_id = current_snapshot.snapshot_id
),
period_spine as (
    select period_index
    from (select max(period_index) as last_index from observed) as bounds,
         range(2023 * 4, bounds.last_index + 1) as periods(period_index)
)
select
    cast(cast(floor(period_index / 4) as integer) as varchar) as fiscal_year,
    'Q' || cast(period_index % 4 + 1 as varchar) || ' - '
        || cast(cast(floor(period_index / 4) as integer) as varchar) as fiscal_quarter,
    cast(period_index % 4 + 1 as integer) as fiscal_quarter_number,
    period_index as fiscal_period_index
from period_spine
    );
    
  