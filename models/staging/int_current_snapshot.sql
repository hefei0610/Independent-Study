select
    snapshot_id,
    source_url,
    acquisition_method,
    retrieved_at_utc,
    loaded_utc
from {{ ref('stg_source_snapshots') }}
qualify row_number() over (
    order by retrieved_at_utc desc nulls last, loaded_utc desc, snapshot_id desc
) = 1
