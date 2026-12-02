
    
    

select
    institution_id as unique_field,
    count(*) as n_records

from "bcar"."analytics"."dim_institutions"
where institution_id is not null
group by institution_id
having count(*) > 1


