
    
    

select
    snapshot_id as unique_field,
    count(*) as n_records

from "bcar"."analytics"."stg_source_snapshots"
where snapshot_id is not null
group by snapshot_id
having count(*) > 1


