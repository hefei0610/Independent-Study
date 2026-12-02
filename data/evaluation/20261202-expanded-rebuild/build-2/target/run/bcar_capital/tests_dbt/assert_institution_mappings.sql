
    
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  select *
from "bcar"."analytics"."dim_institutions"
where industry_group <> 'Domestic Banks'
   or not (
       (institution_id = '27997' and institution_name = 'Royal Bank of Canada')
       or (institution_id = '27999' and institution_name = 'The Toronto-Dominion Bank')
       or (institution_id = '28002' and institution_name = 'National Bank of Canada')
   )
  
  
      
    ) dbt_internal_test