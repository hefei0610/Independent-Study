
    
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  
    
    

with all_values as (

    select
        dpa as value_field,
        count(*) as n_records

    from "bcar"."analytics"."stg_bank_capital_observations"
    group by dpa

)

select *
from all_values
where value_field not in (
    '1000','1008','1009','1189','1551','1606','1639','1202'
)



  
  
      
    ) dbt_internal_test