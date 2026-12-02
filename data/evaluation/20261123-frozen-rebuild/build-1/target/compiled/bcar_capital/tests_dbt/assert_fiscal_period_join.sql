select o.*
from "bcar"."analytics"."fct_bank_capital_observations" as o
left join "bcar"."analytics"."dim_fiscal_periods" as p
    on o.fiscal_year = p.fiscal_year and o.fiscal_quarter = p.fiscal_quarter
where p.fiscal_period_index is null