select 1 as failure
where (select count(*) from "bcar"."analytics"."dim_fiscal_periods") = 0
   or (select min(fiscal_period_index) from "bcar"."analytics"."dim_fiscal_periods") <> 2023 * 4