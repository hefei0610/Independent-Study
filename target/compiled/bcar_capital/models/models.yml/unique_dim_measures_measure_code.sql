
    
    

select
    measure_code as unique_field,
    count(*) as n_records

from "bcar"."analytics"."dim_measures"
where measure_code is not null
group by measure_code
having count(*) > 1


