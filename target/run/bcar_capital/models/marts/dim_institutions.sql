
    

    create  table
      "missing_value"."analytics"."dim_institutions__dbt_tmp"
  
    
    as (
      select *
from (values
    ('27997', 'Royal Bank of Canada', 'Domestic Banks'),
    ('27999', 'The Toronto-Dominion Bank', 'Domestic Banks'),
    ('28002', 'National Bank of Canada', 'Domestic Banks')
) as verified(institution_id, institution_name, industry_group)
    );
    
  