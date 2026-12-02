
    

    create  table
      "bcar"."analytics"."dim_measures__dbt_tmp"
  
    
    as (
      select *
from (values
    ('1000', 'cet1_ratio', 'Common Equity Tier 1 (CET1) capital ratio (%)', '%'),
    ('1008', 'tier1_ratio_before_floor',
        'BA, Ratio Calculations, Tier 1 capital ratio (%) - before floor', '%')
) as verified(dpa, measure_code, measure_label, unit_symbol)
    );
    
  