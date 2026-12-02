select snapshot_id, scope_id, selected_observation_count, scope_json, applied_utc
from {{ source('ingestion', 'scope_loads') }}
