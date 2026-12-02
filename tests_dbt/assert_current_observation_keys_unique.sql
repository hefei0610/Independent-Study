select institution_id, fiscal_year, fiscal_quarter, dpa
from {{ ref('fct_bank_capital_observations') }}
group by all
having count(*) <> 1
