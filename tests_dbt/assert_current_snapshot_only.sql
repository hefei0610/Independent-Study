select o.*
from {{ ref('fct_bank_capital_observations') }} as o
cross join {{ ref('int_current_snapshot') }} as current_snapshot
where o.snapshot_id <> current_snapshot.snapshot_id
