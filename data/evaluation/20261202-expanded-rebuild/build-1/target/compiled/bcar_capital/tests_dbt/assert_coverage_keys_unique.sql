select snapshot_id, institution_id, fiscal_year, fiscal_quarter, dpa
from "bcar"."analytics"."fct_bank_measure_coverage"
group by all
having count(*) <> 1