select *
from "bcar"."analytics"."fct_bank_measure_coverage"
where coverage_status <> 'present_numeric' or observation_count <> 1