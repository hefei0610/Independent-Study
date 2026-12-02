select snapshot_id, institution_id, fiscal_year, fiscal_quarter, dpa
from "bcar"."analytics"."stg_bank_capital_observations"
group by all
having count(*) <> 1