
    
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  with expected as (
    select * from (values
        ('1000', 'cet1_ratio', 'Common Equity Tier 1 (CET1) capital ratio (%)', '%', 2023, 1),
        ('1008', 'tier1_ratio_before_floor', 'BA, Ratio Calculations, Tier 1 capital ratio (%) - before floor', '%', 2023, 1),
        ('1009', 'total_ratio_before_floor', 'Ratio Calculations - Total Ratio (%) - before floor', '%', 2023, 2),
        ('1189', 'risk_based_tlac_ratio', 'BA, Ratio Calculations - TLAC ratio (%)', '%', 2023, 2),
        ('1551', 'cet1_capital_net', 'Net common equity tier 1 capital (after all deductions)', 'CAD thousands', 2026, 1),
        ('1606', 'tier1_capital_adjusted_net', 'Adjusted Net Tier 1 Capital', 'CAD thousands', 2023, 2),
        ('1639', 'total_capital_amount', 'Total Capital', 'CAD thousands', 2023, 2),
        ('1202', 'adjusted_rwa', 'BA, Ratio Calculations, Adjusted risk-weighted assets', 'CAD thousands', 2023, 2)
    ) as t(dpa, measure_code, measure_label, unit_symbol, start_year, start_quarter)
    
    where dpa in ('1000', '1008')
    
)
select coalesce(m.dpa, e.dpa) as dpa
from expected as e
full outer join "bcar"."analytics"."dim_measures" as m using (dpa)
where m.dpa is null or e.dpa is null
   or m.measure_code is distinct from e.measure_code
   or m.measure_label is distinct from e.measure_label
   or m.unit_symbol is distinct from e.unit_symbol
   or m.start_year is distinct from e.start_year
   or m.start_quarter is distinct from e.start_quarter
  
  
      
    ) dbt_internal_test