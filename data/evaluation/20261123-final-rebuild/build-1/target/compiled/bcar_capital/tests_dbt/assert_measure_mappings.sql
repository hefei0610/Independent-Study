select *
from "bcar"."analytics"."dim_measures"
where not (
    (dpa = '1000' and measure_code = 'cet1_ratio'
        and measure_label = 'Common Equity Tier 1 (CET1) capital ratio (%)')
    or (dpa = '1008' and measure_code = 'tier1_ratio_before_floor'
        and measure_label = 'BA, Ratio Calculations, Tier 1 capital ratio (%) - before floor')
)