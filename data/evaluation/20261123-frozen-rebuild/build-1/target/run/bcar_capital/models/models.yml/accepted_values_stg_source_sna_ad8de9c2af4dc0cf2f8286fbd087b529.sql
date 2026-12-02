
    
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  
    
    

with all_values as (

    select
        acquisition_method as value_field,
        count(*) as n_records

    from "bcar"."analytics"."stg_source_snapshots"
    group by acquisition_method

)

select *
from all_values
where value_field not in (
    'api','csv'
)



  
  
      
    ) dbt_internal_test