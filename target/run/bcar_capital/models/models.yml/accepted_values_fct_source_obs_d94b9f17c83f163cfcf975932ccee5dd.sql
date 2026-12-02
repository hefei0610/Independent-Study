
    
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  
    
    

with all_values as (

    select
        change_type as value_field,
        count(*) as n_records

    from "bcar"."analytics"."fct_source_observation_revisions"
    group by change_type

)

select *
from all_values
where value_field not in (
    'added','removed','changed'
)



  
  
      
    ) dbt_internal_test