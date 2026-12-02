select o.*
from "bcar"."analytics"."fct_bank_capital_observations" as o
cross join "bcar"."analytics"."int_current_snapshot" as current_snapshot
where o.snapshot_id <> current_snapshot.snapshot_id